import streamlit as st
import os
import pandas as pd
import numpy as np
import joblib
import torch
from test.test import dataload, datacovert, UnitSplit, interpFunc, calculate_features, scale_data_separately, test_model, calculate_threshold
import plotly.graph_objects as go

st.set_page_config(page_title="模型批量测试平台", layout="wide")
st.title("模型批量测试平台")

# 侧边栏输入
st.sidebar.header("参数设置")
data_folder = st.sidebar.text_input("输入数据文件夹路径（本地）", value="")
model_file = st.sidebar.file_uploader("上传模型文件（.pkl）", type="pkl")
scaler_file = st.sidebar.file_uploader("上传Scaler文件（.pkl）", type="pkl")
axis_options = ["RR", "RL", "X", "TH", "Z1", "Z2"]
selected_axes = st.sidebar.multiselect("选择轴（可多选）", axis_options, default=["RR"])
run_btn = st.sidebar.button("开始批量测试")

if run_btn:
    if not data_folder or not os.path.exists(data_folder):
        st.error("请正确输入本地数据文件夹路径！")
        st.stop()
    if not model_file or not scaler_file:
        st.error("请上传模型和Scaler文件！")
        st.stop()
    
    # 1. 数据加载
    file_paths = [os.path.join(data_folder, f) for f in os.listdir(data_folder) if f.endswith('.txt')]
    data_list = []
    for file in file_paths:
        origindata = dataload(file, mode=6)
        if origindata is not None:
            data = datacovert(origindata)
            data_list.append(data)
    st.write(f"共加载 {len(data_list)} 个文件")
    if len(data_list) == 0:
        st.error("未找到有效数据文件！")
        st.stop()

    # 2. 加载模型和scaler
    model = joblib.load(model_file)
    scaler = joblib.load(scaler_file)
    batch_size = 128
    criterion_test = torch.nn.MSELoss(reduction='none')
    axis_vel_limit = {'RR':200, 'RL':200, 'X':200, 'TH':200, 'Z1':200, 'Z2':200}

    # 3. 多轴批量处理
    for axis in selected_axes:
        st.subheader(f"轴：{axis}")
        unit_container = {'data': [], 'time': []}
        for txtdata in data_list:
            df_axis = UnitSplit(txtdata, 'Time', f'Speed_{axis}', f'Torque_{axis}', axis_vel_limit[axis])
            if df_axis:
                intep_data, time = interpFunc(df_axis)
                unit_container['data'].extend(intep_data)
                unit_container['time'].extend(time)
        if not unit_container['data']:
            st.warning(f"轴 {axis} 没有有效数据，跳过。")
            continue
        timestamps = unit_container['time']
        x = pd.to_datetime(timestamps, errors='coerce')
        unit_set = np.stack(unit_container['data'], axis=0)
        trq = unit_set[:, :, 1]  # 只取trq特征
        feature_matrix = calculate_features(trq)
        # 数据归一化
        test_loader = scale_data_separately(scaler, feature_matrix, feature_matrix)
        test_tensor = torch.tensor(test_loader, dtype=torch.float32).unsqueeze(1)
        test_dataset = torch.utils.data.TensorDataset(test_tensor)
        test_loader = torch.utils.data.DataLoader(test_dataset, batch_size=batch_size, shuffle=False)
        # 推理
        test_losses, inputs, outputs = test_model(model, test_loader, criterion_test)
        # 阈值
        threshold = calculate_threshold(test_losses[:100])
        # 假设 test_losses 和 x 已准备好
        df_loss = pd.DataFrame({
            'Time': x,
            'Test Losses': test_losses
        })

        fig_loss = go.Figure()
        fig_loss.add_trace(go.Scatter(
            x=df_loss['Time'],
            y=df_loss['Test Losses'],
            mode='lines',
            name='Test Loss'
        ))
        fig_loss.update_layout(
            title=f"{axis} Loss 曲线",
            xaxis_title="Time",
            yaxis_title="Loss"
        )

        st.plotly_chart(fig_loss, use_container_width=True)

        feature_df = pd.DataFrame(feature_matrix)
        feature_df['Time'] = x

        fig_feat = go.Figure()
        for i in range(min(8, feature_df.shape[1])):
            fig_feat.add_trace(go.Scatter(
                x=feature_df['Time'],
                y=feature_df[i],
                mode='lines',
                name=f'Feature {i + 1}'
            ))

        fig_feat.update_layout(
            title=f"{axis} 前8维特征曲线",
            xaxis_title="Time",
            yaxis_title="Feature Value"
        )

        st.plotly_chart(fig_feat, use_container_width=True)