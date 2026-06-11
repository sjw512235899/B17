import pickle
from datetime import datetime

import pandas as pd
# pyinstaller --onefile --hidden-import=model_single -D -i sineva.ico SinPDM_v2.py

# pyinstaller --onefile --hidden-import=model_v2 -D -i sineva.ico b9PDM_v2.py

#pyinstaller -D -i sineva.ico DeployB9.py
# pyinstaller --onefile  -D -i sineva.ico app.py
import numpy as np
import cufflinks as cf

path = r"C:\data\pump\pump78_2025_08_13.csv"
path2 = r"D:\shuju\B17data\FPHT10-HPCP-RB3\hpcp3227\FPHT10-HPCP-RB3+ServoData_00_20250227_100104_1200100000_1100100000_eaae82b7f32048fa9dfdc147fd604611.txt"
columns_list  = ['time', '1', '2', '3', '4', 'rl_t', 'z1_t', 'th_t', 'x_t', 'z2_t']

usecols = [0, 2, 3, 5, 6, 8, 9, 10, 11, 12]

# 读取数据
data = pd.read_csv(path, header=None, names=columns_list, usecols=usecols)
data1 = pd.read_csv(path2, header=None, names=columns_list, usecols=usecols)

dat = pd.concat([data['time'], data['x_t'] , data1['x_t'], data['x_s'], data1['x_s']], axis=1)
dat.columns = ['time','Torque_X', 'Torque1_X','Speed_X', 'Speed1_X']


# with open(fr"D:\shuju\B17data\FPHT12-OVEN-RB1_RL.pkl", 'rb') as f:
#      x = pickle.load(f)
# 设置 Time 为索引，以便在绘图时作为 x 轴
dat.set_index('time', inplace=True)
# 配置 cufflinks 使用 plotly
# 确保 Time 列为日期时间格式
# dat['time'] = pd.to_datetime(dat['time'], errors='coerce')

# 绘制前 18 列的数据，并将 'Time' 列作为 X 轴
fig = dat.iplot(
    title="Plot of the first 18 columns",
    xTitle="time",
    yTitle="Values",
    kind="line",
    asFigure=True,
)
# 显示图表
fig.write_html(fr"D:\shuju\B17data\results\V9\1.html")
# # 配置 cufflinks 使用 plotly

