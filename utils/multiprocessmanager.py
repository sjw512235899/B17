#!/usr/bin/env python
# -*- coding: utf-8 -*-
# @Time    : 2024/8/5 17:35
# @Author  : 
# @ProjectName :PyCharm
# @File    : multiprocessmanager.py
# @Description :多进程管理类

import multiprocessing
import time

class MultiProcessManagerCl:
    def __init__(self, max_processes):
        self.processes = []
        self.max_processes = max_processes

    def addAndStartProcess(self, target, *args, **kwargs):
        """
        添加一个新的子进程到进程列表，并立即启动它。
        参数:
        - target: 子进程要执行的目标函数。
        - args: 传递给目标函数的位置参数。
        - kwargs: 传递给目标函数的关键字参数。
        """
        # 清理已经结束的进程
        self.processes = [p for p in self.processes if p.is_alive()]

        # 如果当前进程数未达到最大限制，启动新进程
        if len(self.processes) < self.max_processes:
            p = multiprocessing.Process(target=target, args=args, kwargs=kwargs)
            p.start()
            self.processes.append(p)
        else:
            # 如果当前进程数已达最大限制，等待某个进程结束再启动新的进程
            while len(self.processes) >= self.max_processes:
                self.processes = [p for p in self.processes if p.is_alive()]
                time.sleep(0.1)  # 适当延迟，避免频繁占用 CPU

            # 启动新的进程
            p = multiprocessing.Process(target=target, args=args, kwargs=kwargs)
            p.start()
            self.processes.append(p)

    def joinProcesses(self):
        """
        等待所有子进程完成。
        """
        for process in self.processes:
            process.join()

    def terminateProcesses(self):
        """
        终止所有子进程。
        """
        for process in self.processes:
            process.terminate()


# 示例用法：工作函数
def workerFunction(name, duration):
    print(f"Worker {name} started.")
    time.sleep(duration)  # 模拟工作
    print(f"Worker {name} finished.")

# 主测试代码
if __name__ == '__main__':
    # 创建一个最大进程数为 3 的多进程管理器
    manager = MultiProcessManagerCl(max_processes=3)

    # 启动 5 个进程
    for i in range(10):
        # 为每个进程传递不同的参数 (名称和时长)
        manager.addAndStartProcess(workerFunction, f"Task-{i+1}", duration=2)

    # 等待所有进程完成
    manager.joinProcesses()

    print("All processes finished.")
