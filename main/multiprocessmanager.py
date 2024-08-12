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
	def __init__(self):
		self.processes = []

	def addAndStartProcess(self, target, *args, **kwargs):
		"""
		添加一个新的子进程到进程列表，并立即启动它。
		参数:
		- target: 子进程要执行的目标函数。
		- args: 传递给目标函数的位置参数。
		- kwargs: 传递给目标函数的关键字参数。
		"""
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


# 示例用法
def workerFunction(name, duration):
	print(f"Worker {name} started.")
	time.sleep(duration)  # 模拟工作
	print(f"Worker {name} finished.")


if __name__ == "__main__":
	manager = MultiProcessManagerCl()

	# 添加并立即启动多个子进程
	manager.addAndStartProcess(workerFunction, "A", 3)
	manager.addAndStartProcess(workerFunction, "B", 2)
	manager.addAndStartProcess(workerFunction, "C", 4)

	# 等待所有子进程完成
	manager.joinProcesses()

# 如果需要终止所有子进程
# manager.terminate_processes()
