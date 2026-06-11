import os
try:
	import cufflinks as cf  # only used for offline plotting in __main__
except ModuleNotFoundError:
	cf = None
from collections import defaultdict
from collections import deque
from datetime import datetime, timedelta
from models.model_CAE import CAE
import joblib
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from scipy.interpolate import interp1d
from scipy.signal import medfilt
from scipy.stats import skew, kurtosis
from torch import optim
from torch.utils.data import DataLoader, TensorDataset
from utils.tools import configData, get_absolute_path


class SIPDM:
	def __init__(self, device_config):
		super(SIPDM, self).__init__()
		self.device_name = device_config.get('device_name')
		self.scale = [get_absolute_path(f"{device_config['base_path']}{configData['suffixes'][key]}")
					  for key in configData['suffixes'] if key.endswith('_scale')]
		self.CAEmodel = [get_absolute_path(f"{device_config['base_path']}{configData['suffixes'][key]}")
						 for key in configData['suffixes'] if key.endswith('_CAEmodel')]
		self.history = {}
		self.history_max_size = 200 #计算速度扭矩趋势的txt数量
		self.robot_speeds = {}
		# self.max_capacity = configData["auto_update"]['model_upgrade_datas'] #变速，微调需要收集的txt数量
		self.Device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')


	def process_rawdata(self, df_origin, robot_speed, dfthreshold_axis,axis_name, speed_change_label):
		df_servodata = self.datacovert(df_origin)
		threshold_axis = self.get_axis_threshold(dfthreshold_axis)
		axis_vel_limit = [200, 200, 200, 200, 200, 200]
		algo_results = []
		for axis,scale,model,vel_limit in zip(axis_name,self.scale,self.CAEmodel,axis_vel_limit):
			##速度，扭矩分析模块
			max_speed, max_torque = self.maxvalue_calculate(df_servodata, f'Speed_{axis}', f'Torque_{axis}')
			torque_trend = self.trend_calculate(f'{self.device_name}_torque_{axis}', max_torque,robot_speed,mode = "T")
			speed_trend = self.trend_calculate(f'{self.device_name}_speed_{axis}', max_speed,robot_speed,mode = "S")

			##预警模块
			if speed_change_label:
				prediction = 0
				axis_alarm_result = 0
				healthy_value = 90
				feature_matrix = 0
			else:
				df_axis = self.UnitSplit(df_servodata, f'Speed_{axis}', f'Torque_{axis}',vel_limit)
				if df_axis:
					feature_matrix = self.calculate_features(df_axis, [f'Torque_{axis}'], 5, 50)
					scaled_feature = self.scale_data(feature_matrix,scale)
					axis_prediction = self.test_data(scaled_feature, model)  ##模型诊断
					axis_prediction = list(np.where(np.isnan(axis_prediction), 0, axis_prediction)) ##出现nan，都变为0
					diagnostic_axis,healthy_score = self.diagnostic_output(axis_prediction, threshold_axis,f'threshold_{axis}') ##映射为0,1,2,3
					axis_alarm_result = self.axis_alarm(diagnostic_axis)    ##txt的报警规则
					indices_of_alarm = [index for index, value in enumerate(diagnostic_axis) if value == axis_alarm_result]
					prediction =  max(axis_prediction)   # max([axis_prediction[i] for i in indices_of_alarm])  ##txt的预测值为相应报警等级的最大值
					healthy_value = min([healthy_score[i] for i in indices_of_alarm])

				else:
					prediction = 0
					axis_alarm_result = 0
					healthy_value = 90
					feature_matrix = 0
			##RUL预测模块


			range_key = float((threshold_axis[f"threshold_{axis}"].iloc[0]).split(',')[1])
			algo_results.append({
				"id": 'B17_V1.0_20241031',
				"key": axis,
				"feature": 1,   #feature_matrix.tolist(),  ####特征入库
				"max_torque": int(max_torque),
				"max_speed": int(max_speed),
				"value": "{:.6f}".format(prediction), # 诊断值
				"range": "{:.6f}".format(range_key),  # 使用对应轴的阈值(大的)
				"result": axis_alarm_result,  #0，1，2，3 （正常，一级故障，二级故障，严重故障）
				"health_value": "{:.4f}".format(healthy_value), #0-100的值，100-75，75-50，50-25，25-0，（深绿色，浅绿色，黄色，红色）
				"health_result": axis_alarm_result,  #0，1，2，3，
				"trend_factor_torque": torque_trend, #0，1，2，3（平稳，上升, 下降，趋势异常）
				"trend_factor_speed": speed_trend,  #0，1，2，3（平稳，上升，下降，趋势异常）
				"trend_detail": 1,
				"detail": 0 if axis_alarm_result >= 1 else 1
			})
		return algo_results


	def trend_calculate(self, prediction_type, prediction,robot_speed,mode):
		if prediction_type not in self.history:
			self.history[prediction_type] = deque(maxlen=self.history_max_size)
		self.history[prediction_type].append(prediction)
		x = np.arange(self.history_max_size)
		y = self.history[prediction_type]
		if len(y) < self.history_max_size:
			trend = 0
		else:
			if mode == "S":
				slope, intercept = np.polyfit(x, y, 1)
				if -2 < float(slope) < 2:
					trend = 0
				elif 2 <= float(slope) < 5:
					trend = 1
				elif -5 < float(slope) <= -2:
					trend = 2
				else:
					trend = 3
			elif mode == "T":
				slope, intercept = np.polyfit(x, y, 1)
				if -0.2 < float(slope) < 0.2:
					trend = 0
				elif 0.2 <= float(slope) < 0.5:
					trend = 1
				elif -0.5 < float(slope) <= -0.2:
					trend = 2
				else:
					trend = 3
			else:
				trend = 0
		return trend

	def get_axis_threshold(self, dfthreshold_axis):
		threshold_axis = {
			'threshold_RL': dfthreshold_axis[dfthreshold_axis['key_name'] == 'RL']['axis_threshold'],
			'threshold_TH': dfthreshold_axis[dfthreshold_axis['key_name'] == 'TH']['axis_threshold'],
			'threshold_X': dfthreshold_axis[dfthreshold_axis['key_name'] == 'X']['axis_threshold'],
			'threshold_Z1': dfthreshold_axis[dfthreshold_axis['key_name'] == 'Z1']['axis_threshold'],
			'threshold_Z2': dfthreshold_axis[dfthreshold_axis['key_name'] == 'Z2']['axis_threshold'],
			'threshold_RR': dfthreshold_axis[dfthreshold_axis['key_name'] == 'RR']['axis_threshold'],
		}
		return threshold_axis


	def UnitSplit(self,df,arg_speed, arg_torgue,vel_limit):
		data_container = []
		signal_vel_datas = df[arg_speed].tolist()
		unit_label, act_unit_idx = self.actUnitSplitFunc(signal_vel_datas, 15, vel_limit)
		axis_data = pd.concat([df[arg_speed],df[arg_torgue]],axis=1)
		if unit_label == 1:
			for i in range(len(act_unit_idx)):
				active_unit_data = axis_data.iloc[act_unit_idx[i][0]:act_unit_idx[i][1] + 1]
				data_container.append(active_unit_data)
		else:
			data_container = 0
		return data_container

	def check_speed(self, eqpName, robot_speed):
		if eqpName not in self.robot_speeds:
			self.robot_speeds[eqpName] = deque(maxlen=self.max_capacity)
		self.robot_speeds[eqpName].append(robot_speed)
		if len(self.robot_speeds[eqpName]) >= self.max_capacity:
			first_speed = self.robot_speeds[eqpName][-1]
			last_speed = self.robot_speeds[eqpName][1]
			last_speed1 = self.robot_speeds[eqpName][0]
			if abs(last_speed1 - first_speed) > 2:
				speed_change_label = True
			else:
				speed_change_label = False
			if abs(last_speed - last_speed1) > 2:
				model_change_label = True
			else:
				model_change_label = False
		else:
			speed_change_label = False
			model_change_label = False
		return speed_change_label, model_change_label


	def check_upgrade(self,threshold_axis_tabel,configData,model_change_label):
		current_time = datetime.now()
		last_update_time = threshold_axis_tabel[0].update_time
		if (current_time - last_update_time) >= timedelta(days=configData["auto_update"]['model_upgrade_days']) or model_change_label:
			return True
		else:
			return False


	def auto_upgrade(self,df_axis_feature_data,axis_name,eqpName,configData):
		new_axis_threshold_dict = {}
		current_time = datetime.now()
		for axis ,model in zip(axis_name,self.CAEmodel):
			axis_features = pd.DataFrame(df_axis_feature_data[df_axis_feature_data['key'] == f'{axis}']['feature'])
			criterion_train = nn.MSELoss(reduction='mean')
			num_epochs = configData["auto_update"]['num_epochs']
			batch_size = configData["auto_update"]['batch_size']
			lr = configData["auto_update"]['lr']
			optimizer = optim.Adam(model.parameters(), lr=lr)
			# 冻结编码器中的卷积层
			for module in model.encoder:
				if isinstance(module, nn.Conv1d):
					for param in module.parameters():
						param.requires_grad = False
			X_train_tensor = torch.tensor(axis_features, dtype=torch.float32).unsqueeze(1)
			train_loader = DataLoader(TensorDataset(X_train_tensor), batch_size=batch_size, shuffle=True)
			train_losses, trained_model = self.train_model(model, train_loader, criterion_train, optimizer, num_epochs)
			joblib.dump(trained_model, f"D:\monitor_service\_internal\config\{eqpName}\{eqpName}_{axis}_CAEmodel.pkl")
			new_axis_threshold = self.calculate_threshold(train_losses)
			new_axis_threshold_dict.update({f'{axis}':[new_axis_threshold,current_time]})
		# # 仅阈值更新
		# for axis in axis_name:
		# 	diagnose_str = list(df_axis_feature_data[df_axis_feature_data['key_name'] == f'{axis}']['value'])
		# 	diagnose_value = [float(x) for x in diagnose_str]
		# 	new_axis_threshold = self.calculate_threshold(diagnose_value)
		# 	new_axis_threshold_dict.update({f'{axis}': [new_axis_threshold, current_time]})
		return new_axis_threshold_dict

	def train_model(self, model, dataloader, criterion, optimizer, num_epochs):
		model.to(self.Device)
		model.train()
		train_losses = []
		epoch_losses = []
		for epoch in range(num_epochs):
			running_loss = 0.0
			for data in dataloader:
				inputs = data[0].to(self.Device)
				optimizer.zero_grad()
				outputs = model(inputs)
				loss = criterion(outputs, inputs)
				loss.backward()
				optimizer.step()
				running_loss += loss.item() * inputs.size(0)
			epoch_loss = running_loss / len(dataloader.dataset)
			epoch_losses.append(epoch_loss)
		return train_losses, model

	def test_data(self, test_dataframe, model):
		criterion = nn.MSELoss(reduction='none')
		X_test_tensor = torch.tensor(test_dataframe, dtype=torch.float32)
		X_test_tensor = X_test_tensor.unsqueeze(1)
		test_dataset = TensorDataset(X_test_tensor)
		test_loader = DataLoader(test_dataset, batch_size=128, shuffle=False)
		# model.to(self.Device)
		model.eval()
		test_losses = []
		with torch.no_grad():
			for data in test_loader:
				inputs = data[0]
				outputs = model(inputs)
				loss = criterion(outputs, inputs).mean(dim=(1,2))
				test_losses.extend(loss.cpu().numpy())
		return test_losses

	@staticmethod
	def diagnostic_output(score_list,threshold_axis, axis_name):
		diagnostic = []
		healthy_score = []
		threshold0 = float((threshold_axis[axis_name].iloc[0]).split(',')[0])
		threshold1 = float((threshold_axis[axis_name].iloc[0]).split(',')[1])
		for score in score_list:
			if float(score) < threshold0:
				prediction_robot = 0 #'设备正常'
				# 映射到 [75, 100) 区间
				mapped_score = 75 + 25 * (1 - (float(score) / threshold0))
			elif threshold0 <= float(score) < threshold1:
				prediction_robot = 1 #'设备一级故障'
				# 映射到 [50, 75) 区间
				mapped_score = 50 + 25 * (1 - ((float(score) - threshold0) / (
						threshold1 - threshold0)))
			elif threshold1 <= float(score) < threshold1 * 1.5:
				prediction_robot = 2 #'设备二级故障'
				# 映射到 [25, 50) 区间
				mapped_score = 25 + 25 * (1 - ((float(score) - threshold1) / (
					(threshold1 * 1.5) - threshold1)))
			else:
				prediction_robot = 3 #'设备三级故障'
				# 映射到 [0, 25) 区间
				mapped_score = 0 + 25 * (1 - ((float(score) - threshold1 * 2.2) / (
						(threshold1 * 2.5) - (threshold1 * 2.2))))
				if mapped_score < 0:
					mapped_score = 10
			diagnostic.append(prediction_robot)
			healthy_score.append(mapped_score)
		return diagnostic, healthy_score

	@staticmethod
	def datacovert(data):
		columns_list = ['Time', 'PositionError_RR', 'Speed_RR', 'PositionError_RL', 'Speed_RL',
						'PositionError_Z1', 'Speed_Z1', 'PositionError_TH', 'Speed_TH',
						'PositionError_X', 'Speed_X', 'PositionError_Z2', 'Speed_Z2',
						'Torque_RR', 'Torque_RL', 'Torque_Z1', 'Torque_TH', 'Torque_X', 'Torque_Z2']
		# 数据库数据的列名
		# selected_df = data[
		# 		['TIME', 'RR_PD', 'RR_S', 'RL_PD', 'RL_S', 'Z1_PD', 'Z1_S', 'TH_PD', 'TH_S', 'X_PD', 'X_S', 'Z2_PD',
		# 		 'Z2_S','RR_T', 'RL_T', 'Z1_T', 'TH_T', 'X_T', 'Z2_T']].copy()
		selected_df = data[
			['time', 'rr_pd', 'rr_s', 'rl_pd', 'rl_s', 'z1_pd', 'z1_s', 'th_pd', 'th_s', 'x_pd', 'x_s', 'z2_pd',
			 'z2_s', 'rr_t', 'rl_t', 'z1_t', 'th_t', 'x_t', 'z2_t']].copy()

		selected_df.columns = columns_list
		numeric_columns = [col for col in selected_df.columns if col != 'Time']
		selected_df[numeric_columns] = selected_df[numeric_columns].apply(pd.to_numeric, errors='coerce')
		selected_df.set_index('Time', inplace=True)
		return selected_df

	@staticmethod
	def calculate_features(dataframe, arg, band_num, band_width):
		##dataframe (N,M) N长度，M样本个数
		##arg,特征名称
		##band_num, 分几个频带, 建议5
		##band_width, 频带宽度, 建议50
		feature_matrix = []
		for i in range(len(dataframe)):
			features = []
			raw_unit_trq = dataframe[i][arg].values
			original_len = len(raw_unit_trq)
			new_index = np.linspace(0, original_len - 1, num=512)
			trq_interpolator = interp1d(np.arange(original_len), raw_unit_trq.flatten(), kind='linear', fill_value="extrapolate")
			data = trq_interpolator(new_index)
			sampling_frequency = 125

			max_value = np.max(data)  # 最大值
			min_value = np.amin(data)  # 最小值
			p_p_value = max_value - min_value  # 峰峰值
			mean = np.mean(data)  # 均值
			square_root_amplitude = (np.sum(np.sqrt(abs(data))) / len(data)) ** 2  # 方根幅值
			std = np.std(data)  # 标准差
			kur = kurtosis(data)  # 峭度
			skewness = skew(data)  # 偏度
			features = [max_value, min_value,p_p_value, mean, square_root_amplitude,
						std, kur, skewness]
			# fft前，去均值
			data = data - mean
			data_fft = np.fft.fft(data)
			#分频段计算特征
			for i in range(band_num):
				mag = np.abs(data_fft)[6 + (i * band_width): 6 + ((i + 1) * band_width)]  # 信号幅值
				freq = np.fft.fftfreq(len(data), 1 / sampling_frequency)[6 + (i * band_width): 6 + ((i + 1) * band_width)]
				ps = mag ** 2 / band_width  # 功率谱
				fc = np.sum(freq * ps) / np.sum(ps)  # 重心频率
				mf = np.mean(ps)  # 平均频率
				ef = np.sum(mag ** 2)  # 能量
				vf = np.sum((freq - fc) ** 2 * ps) / np.sum(ps)  # 频率方差
				features.extend([fc, mf, ef, vf])
			feature_matrix.append(features)
		feature_matrix_np = np.array(feature_matrix)
		return feature_matrix_np

	@staticmethod
	def scale_data(data, scaler):
		flattened_data = data
		normalized_data = scaler.transform(flattened_data)
		x_scaler = normalized_data
		return x_scaler

	@staticmethod
	def axis_alarm(diagnostic_axis):
		N = len(diagnostic_axis)
		zero_ratio = (diagnostic_axis.count(0))/N
		one_ratio  = (diagnostic_axis.count(1))/N
		two_ratio  = (diagnostic_axis.count(2))/N
		three_ratio = (diagnostic_axis.count(3))/N
		if zero_ratio >= 0.7:
			pred_value = 0
		else:
			max_value = max(one_ratio,two_ratio,three_ratio)
			if max_value == one_ratio and max_value >= 0.2:
				pred_value = 1
			elif max_value == two_ratio and max_value >= 0.2:
				pred_value = 2
			elif max_value == three_ratio and max_value >= 0.2:
				pred_value = 3
			else:
				pred_value = 0
		return pred_value

	@staticmethod
	def maxvalue_calculate(df_servodata, speed_column,torque_column):
		max_speed = np.max(df_servodata[speed_column])
		max_torque = np.max(df_servodata[torque_column])
		return max_speed,max_torque

	@staticmethod
	def actUnitSplitFunc(signal_vel_datas, window_size, vel_limit):
		vel_smo = abs(medfilt(signal_vel_datas, kernel_size=window_size))
		vel_len = len(vel_smo)
		cal_label = False
		act_idx = [-1, -1]
		act_idx_list, max_vel_list = [], []

		for idx in range(0, vel_len - 4):
			vel0, vel1, vel2, vel3, vel4 = vel_smo[idx], vel_smo[idx + 1], vel_smo[idx + 2], vel_smo[idx + 3], vel_smo[idx + 4]
			if (~cal_label) and ((vel0 <= 2) and (vel0 <= vel1) and (vel1 <= vel2) and (vel2 <= vel3) and (vel3 <= vel4) and (vel4 > vel0)):
				cal_label = True
				act_idx[0] = idx
			if (cal_label) and ((vel4 <= 50) and (vel4 <= vel3) and (vel3 <= vel2) and (vel2 <= vel1) and (vel1 <= vel0) and (vel0 > vel4)):
				cal_label = False
				end_idx = min(idx + 50, len(vel_smo))  # 确保不会超出数据长度
				subarray = vel_smo[idx:end_idx]
				# 找到子数组中的最小值的索引
				min_idx_in_subarray = np.argmin(subarray)
				act_idx[-1] = idx + min_idx_in_subarray
			if ((act_idx[0] != -1) & (act_idx[-1] != -1)):
				act_unit_vel = vel_smo[act_idx[0]:(act_idx[-1] + 1)]
				act_vel_max = max(act_unit_vel)
				if act_vel_max > vel_limit:
					act_idx_list.append(act_idx)
				act_idx = [-1, -1]

		if len(act_idx_list) == 0:
			unit_label = 0
			act_unit_idx = []
		else:
			unit_label = 1
			act_unit_idx = act_idx_list

		return unit_label, act_unit_idx

	@staticmethod
	def calculate_threshold(diagnosis_data):
		try:
			# 计算3σ阈值
			max = np.mean(diagnosis_data)
			std_dev = np.std(diagnosis_data)
			threshold_3sigma = f"{2*(max + 3 * std_dev)},{3*(max + 3 * std_dev)}"
			return threshold_3sigma

		except Exception as e:
			print(f"阈值计算出现错误: {e}")
			return None, None, None


if __name__ == '__main__':
	def dataload(path):
		if path.endswith('.txt'):
			try:
				columns_list = ['time', 'rr_pd', 'rr_s', 'rl_pd', 'rl_s', 'z1_pd', 'z1_s', 'th_pd', 'th_s', 'x_pd', 'x_s', 'z2_pd',
			                    'z2_s', 'rr_t', 'rl_t', 'z1_t', 'th_t', 'x_t', 'z2_t']

				usecols = [0, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18, 25, 27, 29, 31, 33, 35]

				df_servodata = pd.read_csv(path, header=None, names=columns_list, usecols=usecols, parse_dates=['time'])
				return df_servodata
			except Exception as e:
				print(f"Error during data loading: {e}. Skipping file: {path}")
				return None



	def search_trace_speed(servodata_encode,df_trace):
		try:
			collection_data = df_trace[df_trace['servodata_encode'] == servodata_encode]
			port = collection_data['port'].nunique()
			layers = collection_data['layers'].nunique()
			motion_2 = (collection_data['motion'].value_counts().get(2, 0)) // 2 + 1
			motion_12 = (collection_data['motion'].value_counts().get(12, 0)) // 2 + 1

			robot_speed = sum(collection_data['speed'].to_list()) // len(collection_data['speed'].to_list())
			robot_motion = f"在这段周期内Robot进行{motion_2}次取片，{motion_12}次放片，共经过{port}个Port口，在{layers}种不同层位置取放片"
			return robot_speed, robot_motion
		except Exception as e:
			print(f"Error during trace search: {e}")
			return None


	def get_all_config(config, device_name):
		# 根据传入的device_name获取设备配置
		device_config = next((device for device in config['devices'] if device['device_name'] == device_name), None)

		return device_config


	device = 'FPHT10-HPCP-RB3'
	folder_path = fr"D:\shuju\B17data\FPHT10-HPCP-RB3\hpcp3227"
	device_config = get_all_config(configData, device)
	data = {
			'key_name': ['RL', 'TH', 'X', 'Z1', 'Z2', 'RR'],
			'axis_threshold': ["0.0045,0.0075",
							   "0.0088,0.012",
							   "0.0097,0.018",
							   "0.006,0.009",
							   "0.009,0.00135",
							   "0.00375,0.006"]
		}
	dfthreshold_axis = pd.DataFrame(data)
	axis_name = ['X']
	pdm = SIPDM(device_config)
	lis = defaultdict(list)
	# 读取并处理文件
	column_list = ['device', 'date', 'time', 'status_code', 'status_type', 'motion', 'port', 'layers',
						   'axis_r_type', 'action', 'speed', 'servodata_encode', 'empty1', 'empty2']
	# df_trace = pd.read_csv(r"D:\shuju\B17data\Trace文件\FPHT02-OVEN-RB1_Trace.csv", sep=',', header=0, names=column_list, index_col=None,
	# 					   low_memory=False)
	x = []
	x1 = []
	for filename in os.listdir(folder_path):
		print(f'{filename}')
		if filename.endswith('.txt'):
			file_path = os.path.join(folder_path, filename)
			servodata_name = os.path.basename(file_path)
			# 1,_ = search_trace_speed(servodata_name[-36: -4],df_trace)
			data_origin = dataload(file_path)  # 读取到原文件dataframe
			# speed_change_label, model_change_label = pdm.check_speed("FPHT02-OVEN-RB1", 1)
			prediction = pdm.process_rawdata(data_origin, 1,dfthreshold_axis,axis_name, 0 )
			for axis in axis_name:
				lis[f'value_{axis}'].append(next((item["value"] for item in prediction if item["key"] == axis), None))
				lis[f'health_value_{axis}'].append(next((item["health_value"] for item in prediction if item["key"] == axis), None))
				lis[f'result_{axis}'].append(next((item["result"] for item in prediction if item["key"] == axis), None))
				lis[f'value_{axis}'] = [pd.to_numeric(val, errors='coerce') for val in lis[f'value_{axis}']]
				lis[f'health_value_{axis}'] = [pd.to_numeric(val, errors='coerce') for val in
											   lis[f'health_value_{axis}']]
				lis[f'result_{axis}'] = [pd.to_numeric(val, errors='coerce') for val in lis[f'result_{axis}']]
	cf.set_config_file(offline=True)
	cc = pd.DataFrame(lis)
	fig = cc.iplot(
		title="Plot of the first 18 columns",
		xTitle="Time",
		yTitle="Values",
		kind="line",
		asFigure=True
	)
	fig.write_html(fr"D:\shuju\B17data\{device}.html")