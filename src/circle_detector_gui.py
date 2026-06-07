import cv2
import numpy as np
import matplotlib.pyplot as plt
import tkinter as tk
from tkinter import filedialog, ttk, messagebox, Scale, simpledialog
from PIL import Image, ImageTk
import os
import threading
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import json


class CircleDetectorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("圆形检测工具")
        self.root.geometry("1400x900")  # 扩大窗口以适应更多选项卡
        self.root.minsize(1200, 800)
        
        # 添加图标和主题颜色
        self.root.configure(bg="#f0f0f0")
        
        # 存储图像和结果
        self.original_img = None
        self.result_img = None
        self.blurred_img = None
        self.edges_img = None
        self.circles = None
        self.input_path = None
        self.output_path = None
        self.data_path = None
        
        # 参数配置字典，用于保存和加载配置
        self.param_configs = {}
        
        # 添加视场宽度变量（默认1400微米）
        self.field_width = 1400
        self.field_width_var = tk.DoubleVar(value=self.field_width)
        # 为输入框创建单独的StringVar变量
        self.field_width_str = tk.StringVar(value=str(self.field_width))
        
        # 高斯模糊核大小
        self.blur_kernel_var = tk.IntVar(value=9)
        self.blur_kernel_str = tk.StringVar(value="9")
        
        # 最小半径
        self.min_radius_var = tk.IntVar(value=10)
        self.min_radius_str = tk.StringVar(value="10")
        
        # 最大半径
        self.max_radius_var = tk.IntVar(value=100)
        self.max_radius_str = tk.StringVar(value="100")
        
        # 半径偏移量
        self.radius_offset_var = tk.IntVar(value=10)
        self.radius_offset_str = tk.StringVar(value="10")
        
        # 边缘检测参数
        self.param1_var = tk.IntVar(value=100)
        self.param1_str = tk.StringVar(value="100")
        
        # 霍夫变换累加器参数
        self.param2_var = tk.IntVar(value=15)
        self.param2_str = tk.StringVar(value="15")
        
        # 亮度增益参数
        self.brightness_var = tk.DoubleVar(value=1.0)
        self.brightness_str = tk.StringVar(value="1.0")
        
        # 对比度参数
        self.contrast_var = tk.DoubleVar(value=1.0)
        self.contrast_str = tk.StringVar(value="1.0")
        
        self.circles_real_size = []  # 存储实际物理尺寸（微米）的圆数据
        self.canvas_circles = []  # 存储画布上圆的标记，用于点击交互
        
        # 用户画圆的相关变量
        self.user_circle = None  # 存储用户画的圆 (x, y, r)
        self.is_drawing = False  # 是否正在画圆
        self.drawing_start = None  # 画圆的起始点
        self.user_circle_enabled = tk.BooleanVar(value=False)  # 是否启用用户画圆功能
        self.user_circle_radius_offset = 10  # 用户画圆的半径偏移量，默认±10像素
        
        # 当前选中的标签页索引
        self.current_tab_index = 0
        
        # 圆计数变量
        self.circle_count_var = tk.StringVar(value="0")
        
        # 创建主框架
        self.main_frame = ttk.Frame(self.root)
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 创建左右面板
        self.left_panel = ttk.Frame(self.main_frame)
        self.left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 创建右侧面板（带滚动条）
        self.right_panel_container = ttk.Frame(self.main_frame)
        self.right_panel_container.pack(side=tk.RIGHT, fill=tk.Y, padx=5, pady=5)
        
        # 创建Canvas和滚动条
        self.right_canvas = tk.Canvas(self.right_panel_container)
        self.right_scrollbar = ttk.Scrollbar(self.right_panel_container, orient=tk.VERTICAL, command=self.right_canvas.yview)
        self.right_canvas.configure(yscrollcommand=self.right_scrollbar.set)
        
        # 布局Canvas和滚动条
        self.right_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.right_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 创建用于放置控件的框架
        self.right_panel = ttk.Frame(self.right_canvas)
        self.right_canvas.create_window((0, 0), window=self.right_panel, anchor=tk.NW, tags="self.right_panel")
        
        # 配置Canvas滚动区域
        self.right_panel.bind("<Configure>", self.on_frame_configure)
        self.right_canvas.bind("<Configure>", self.on_canvas_configure)
        
        # 绑定鼠标滚轮事件
        self.right_canvas.bind_all("<MouseWheel>", self.on_mousewheel)
        
        # 添加状态栏
        self.status_bar = ttk.Label(self.root, text="就绪", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # 创建图像显示区域
        self.create_image_display()
        
        # 创建参数控制面板
        self.create_control_panel()
        
        # 创建菜单栏
        self.create_menu()
        
        # 绑定窗口大小调整事件
        self.root.bind("<Configure>", self.on_window_configure)
    
    def on_frame_configure(self, event):
        """当右侧面板大小改变时，更新Canvas滚动区域"""
        self.right_canvas.configure(scrollregion=self.right_canvas.bbox("all"))
    
    def on_canvas_configure(self, event):
        """当Canvas大小改变时，调整内部框架的宽度"""
        self.right_canvas.itemconfig("self.right_panel", width=event.width)
    
    def on_mousewheel(self, event):
        """处理鼠标滚轮事件"""
        # 检查鼠标是否在右侧面板上
        x, y = self.root.winfo_pointerxy()
        widget_under_mouse = self.root.winfo_containing(x, y)
        
        # 如果鼠标在右侧面板的任何部分上，滚动Canvas
        if widget_under_mouse and (widget_under_mouse == self.right_canvas or 
                                   widget_under_mouse in self.right_panel.winfo_children() or
                                   self.is_child_of(widget_under_mouse, self.right_panel)):
            self.right_canvas.yview_scroll(int(-1*(event.delta/120)), "units")
    
    def is_child_of(self, widget, parent):
        """检查widget是否是parent的子控件"""
        if widget == parent:
            return True
        if not hasattr(widget, 'master') or widget.master is None:
            return False
        return self.is_child_of(widget.master, parent)
    
    def create_menu(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="打开图像", command=self.open_image)
        file_menu.add_command(label="保存结果图像", command=self.save_result_image)
        file_menu.add_command(label="保存检测数据", command=self.save_data)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        menubar.add_cascade(label="文件", menu=file_menu)
        
        # 编辑菜单
        edit_menu = tk.Menu(menubar, tearoff=0)
        edit_menu.add_command(label="重置参数", command=self.reset_parameters)
        menubar.add_cascade(label="编辑", menu=edit_menu)
        
        # 参数配置菜单
        config_menu = tk.Menu(menubar, tearoff=0)
        config_menu.add_command(label="保存当前参数配置", command=self.save_param_config)
        config_menu.add_command(label="加载参数配置", command=self.load_param_config)
        config_menu.add_command(label="管理配置", command=self.manage_configs)
        menubar.add_cascade(label="参数配置", menu=config_menu)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="使用说明", command=self.show_help)
        help_menu.add_command(label="关于", command=self.show_about)
        menubar.add_cascade(label="帮助", menu=help_menu)
        
        self.root.config(menu=menubar)
    
    def create_image_display(self):
        """创建图像显示区域"""
        # 创建标签页用于显示不同的视图
        self.tabs = ttk.Notebook(self.left_panel)
        self.tabs.pack(fill=tk.BOTH, expand=True)
        
        # 添加标签页切换事件
        self.tabs.bind("<<NotebookTabChanged>>", self.on_tab_changed)
        
        # 原始图像标签页
        self.orig_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.orig_tab, text="原始图像")
        
        # 高斯模糊标签页
        self.blur_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.blur_tab, text="高斯模糊")
        
        # 边缘检测标签页
        self.edge_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.edge_tab, text="边缘检测")
        
        # 检测结果标签页
        self.result_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.result_tab, text="检测结果")
        
        # 数据视图标签页
        self.data_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.data_tab, text="数据视图")
        
        # 原始图像显示
        self.orig_canvas = tk.Canvas(self.orig_tab, bg="white")
        self.orig_canvas.pack(fill=tk.BOTH, expand=True)
        
        # 高斯模糊图像显示
        self.blur_canvas = tk.Canvas(self.blur_tab, bg="white")
        self.blur_canvas.pack(fill=tk.BOTH, expand=True)
        
        # 边缘检测图像显示
        self.edge_canvas = tk.Canvas(self.edge_tab, bg="white")
        self.edge_canvas.pack(fill=tk.BOTH, expand=True)
        
        # 结果图像显示
        self.result_canvas = tk.Canvas(self.result_tab, bg="white")
        self.result_canvas.pack(fill=tk.BOTH, expand=True)
        # 添加结果图像的点击事件
        self.result_canvas.bind("<Button-1>", self.canvas_click)
        
        # 数据视图 - 使用表格显示检测到的圆
        columns = ("序号", "圆心X(像素)", "圆心Y(像素)", "半径(像素)", "圆心X(微米)", "圆心Y(微米)", "半径(微米)")
        
        self.tree = ttk.Treeview(self.data_tab, columns=columns, show="headings")
        # 定义列
        for col in columns:
            self.tree.heading(col, text=col)
            width = 80 if col == "序号" else 100
            self.tree.column(col, width=width, anchor=tk.CENTER)
        
        # 添加滚动条
        scrollbar = ttk.Scrollbar(self.data_tab, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 添加初始提示
        self.show_initial_message()
        
        # 多点拟合圆标签页
        self.fit_tab = ttk.Frame(self.tabs)
        self.tabs.add(self.fit_tab, text="多点拟合圆")
        self.fit_canvas = tk.Canvas(self.fit_tab, bg="white")
        self.fit_canvas.pack(fill=tk.BOTH, expand=True)
        self.fit_param_frame = ttk.Frame(self.fit_tab)
        self.fit_param_frame.pack(fill=tk.X, padx=10, pady=5)
        self.fit_param_label = ttk.Label(self.fit_param_frame, text="请在图像上点击选取3个及以上点进行拟合")
        self.fit_param_label.pack(side=tk.LEFT)
        # 新增按钮框架
        self.fit_btns_frame = ttk.Frame(self.fit_param_frame)
        self.fit_btns_frame.pack(side=tk.RIGHT)
        self.fit_reset_button = ttk.Button(self.fit_btns_frame, text="重置", command=self.reset_fit_points)
        self.fit_reset_button.pack(side=tk.LEFT, padx=2)
        self.fit_undo_button = ttk.Button(self.fit_btns_frame, text="撤回", command=self.undo_fit_point)
        self.fit_undo_button.pack(side=tk.LEFT, padx=2)
        self.fit_save_button = ttk.Button(self.fit_btns_frame, text="保存拟合结果", command=self.save_fit_result)
        self.fit_save_button.pack(side=tk.LEFT, padx=2)
        self.fit_points = []
        self.fit_circle = None
        self.fit_canvas.bind("<Button-1>", self.on_fit_canvas_click)
        self.update_fit_canvas()
    
    def show_initial_message(self):
        """显示初始提示信息"""
        # 原始图像画布上的提示
        self.orig_canvas.delete("all")  # 清除所有内容
        canvas_width = self.orig_canvas.winfo_width()
        canvas_height = self.orig_canvas.winfo_height()
        
        # 如果画布尺寸太小，使用默认值
        if canvas_width < 10:
            canvas_width = 600
        if canvas_height < 10:
            canvas_height = 400
        
        self.orig_canvas.create_text(
            canvas_width // 2, 
            canvas_height // 2,
            text="请打开一个图像文件进行处理",
            font=("Arial", 14),
            fill="gray"
        )
        
        # 其他画布上的提示
        for canvas in [self.blur_canvas, self.edge_canvas, self.result_canvas]:
            canvas.delete("all")  # 清除所有内容
            canvas_width = canvas.winfo_width()
            canvas_height = canvas.winfo_height()
            
            # 如果画布尺寸太小，使用默认值
            if canvas_width < 10:
                canvas_width = 600
            if canvas_height < 10:
                canvas_height = 400
            
            canvas.create_text(
                canvas_width // 2, 
                canvas_height // 2,
                text="运行检测后将在此处显示结果",
                font=("Arial", 14),
                fill="gray"
            )
    
    def create_control_panel(self):
        """创建控制面板"""
        # 标题
        ttk.Label(self.right_panel, text="参数设置", font=("Arial", 12, "bold")).pack(pady=10)
        
        # 创建一个框架来容纳所有参数控件
        param_frame = ttk.LabelFrame(self.right_panel, text="检测参数")
        param_frame.pack(fill=tk.X, padx=5, pady=5)

        # 视场宽度参数（单位：微米）
        ttk.Label(param_frame, text="视场宽度(微米):").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.field_width_entry = ttk.Entry(param_frame, textvariable=self.field_width_str, width=10)
        self.field_width_entry.grid(row=0, column=1, padx=5, pady=5, sticky=tk.W)
        
        # 高斯模糊参数
        ttk.Label(param_frame, text="高斯模糊核大小:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_blur_kernel_str(val):
            self.blur_kernel_str.set(val)
            self.update_blur_preview(switch_tab=True)
        blur_kernel_scale = Scale(param_frame, from_=1, to=51, orient=tk.HORIZONTAL, 
                                variable=self.blur_kernel_var, length=200, resolution=2,
                                command=update_blur_kernel_str)
        blur_kernel_scale.grid(row=1, column=1, padx=5, pady=5)
        
        # 为高斯模糊参数添加输入框
        self.blur_kernel_entry = ttk.Entry(param_frame, textvariable=self.blur_kernel_str, width=5)
        self.blur_kernel_entry.grid(row=1, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 最小半径
        ttk.Label(param_frame, text="最小半径:").grid(row=2, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_min_radius_str(val):
            self.min_radius_str.set(val)
            self.update_radius_preview(switch_tab=True)
        min_radius_scale = Scale(param_frame, from_=1, to=100, orient=tk.HORIZONTAL, 
                                variable=self.min_radius_var, length=200,
                                command=update_min_radius_str)
        min_radius_scale.grid(row=2, column=1, padx=5, pady=5)
        
        # 为最小半径添加输入框
        self.min_radius_entry = ttk.Entry(param_frame, textvariable=self.min_radius_str, width=5)
        self.min_radius_entry.grid(row=2, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 最大半径
        ttk.Label(param_frame, text="最大半径:").grid(row=3, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_max_radius_str(val):
            self.max_radius_str.set(val)
            self.update_radius_preview(switch_tab=True)
        max_radius_scale = Scale(param_frame, from_=40, to=300, orient=tk.HORIZONTAL, 
                                variable=self.max_radius_var, length=200,
                                command=update_max_radius_str)
        max_radius_scale.grid(row=3, column=1, padx=5, pady=5)
        
        # 为最大半径添加输入框
        self.max_radius_entry = ttk.Entry(param_frame, textvariable=self.max_radius_str, width=5)
        self.max_radius_entry.grid(row=3, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 用户画圆功能
        user_circle_frame = ttk.LabelFrame(self.right_panel, text="自定义检测范围")
        user_circle_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # 启用/禁用用户画圆功能
        ttk.Checkbutton(
            user_circle_frame, 
            text="通过画圆设置检测半径范围", 
            variable=self.user_circle_enabled,
            command=self.toggle_user_circle
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, padx=5, pady=5)
        
        # 半径偏移量
        ttk.Label(user_circle_frame, text="半径偏移量(像素):").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_radius_offset_str(val):
            self.radius_offset_str.set(val)
            self.user_circle_radius_offset = int(val)
            if self.user_circle is not None and self.user_circle_enabled.get():
                self.update_radius_from_user_circle()
                # 重新绘制用户圆
                uc_x, uc_y, uc_r = self.user_circle
                min_r = max(1, uc_r - self.user_circle_radius_offset)
                max_r = uc_r + self.user_circle_radius_offset
                
                # 绘制最终的圆
                final_img = self.original_img.copy()
                cv2.circle(final_img, (uc_x, uc_y), uc_r, (0, 255, 0), 2)
                cv2.circle(final_img, (uc_x, uc_y), 2, (0, 0, 255), -1)
                cv2.circle(final_img, (uc_x, uc_y), min_r, (0, 0, 255), 1)
                cv2.circle(final_img, (uc_x, uc_y), max_r, (255, 0, 0), 1)
                
                # 显示半径信息
                cv2.putText(final_img, f"r = {uc_r}", (uc_x + uc_r + 10, uc_y), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                cv2.putText(final_img, f"min_r = {min_r}", (uc_x - 150, uc_y - uc_r - 10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                cv2.putText(final_img, f"max_r = {max_r}", (uc_x - 150, uc_y + uc_r + 20), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                
                # 更新显示
                self.display_image(cv2.cvtColor(final_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像 (已设置检测半径)")
                # 切换到原始图像标签页
                self.tabs.select(0)
        radius_offset_scale = Scale(user_circle_frame, from_=1, to=50, orient=tk.HORIZONTAL,
                                  variable=self.radius_offset_var, length=200,
                                  command=update_radius_offset_str)
        radius_offset_scale.grid(row=1, column=1, padx=5, pady=5)
        
        # 为半径偏移量添加输入框
        self.radius_offset_entry = ttk.Entry(user_circle_frame, textvariable=self.radius_offset_str, width=5)
        self.radius_offset_entry.grid(row=1, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 操作提示
        ttk.Label(
            user_circle_frame, 
            text="使用方法: 在原始图像上按住鼠标左键\n拖动绘制圆，然后释放完成绘制", 
            justify=tk.LEFT
        ).grid(row=2, column=0, columnspan=3, sticky=tk.W, padx=5, pady=5)
        
        # Canny边缘检测参数
        ttk.Label(param_frame, text="边缘检测参数:").grid(row=4, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_param1_str(val):
            self.param1_str.set(val)
            self.update_edge_preview(switch_tab=True)
        param1_scale = Scale(param_frame, from_=10, to=200, orient=tk.HORIZONTAL, 
                            variable=self.param1_var, length=200,
                            command=update_param1_str)
        param1_scale.grid(row=4, column=1, padx=5, pady=5)
        
        # 为边缘检测参数添加输入框
        self.param1_entry = ttk.Entry(param_frame, textvariable=self.param1_str, width=5)
        self.param1_entry.grid(row=4, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 霍夫变换累加器参数
        ttk.Label(param_frame, text="累加器阈值:").grid(row=5, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_param2_str(val):
            self.param2_str.set(val)
        param2_scale = Scale(param_frame, from_=10, to=80, orient=tk.HORIZONTAL, 
                            variable=self.param2_var, length=200,
                            command=update_param2_str)
        param2_scale.grid(row=5, column=1, padx=5, pady=5)
        
        # 为累加器阈值添加输入框
        self.param2_entry = ttk.Entry(param_frame, textvariable=self.param2_str, width=5)
        self.param2_entry.grid(row=5, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 亮度增益参数
        ttk.Label(param_frame, text="亮度增益:").grid(row=6, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_brightness_str(val):
            self.brightness_str.set(val)
            self.update_brightness(switch_tab=True)
        brightness_scale = Scale(param_frame, from_=0.1, to=5.0, orient=tk.HORIZONTAL,
                            variable=self.brightness_var, length=200, resolution=0.1,
                            command=update_brightness_str)
        brightness_scale.grid(row=6, column=1, padx=5, pady=5)
        
        # 为亮度增益添加输入框
        self.brightness_entry = ttk.Entry(param_frame, textvariable=self.brightness_str, width=5)
        self.brightness_entry.grid(row=6, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 对比度参数
        ttk.Label(param_frame, text="对比度:").grid(row=7, column=0, sticky=tk.W, padx=5, pady=5)
        # 滑块改变时更新输入框中的字符串显示
        def update_contrast_str(val):
            self.contrast_str.set(val)
            self.update_contrast(switch_tab=True)
        contrast_scale = Scale(param_frame, from_=0.1, to=10.0, orient=tk.HORIZONTAL,
                          variable=self.contrast_var, length=200, resolution=0.1,
                          command=update_contrast_str)
        contrast_scale.grid(row=7, column=1, padx=5, pady=5)
        
        # 为对比度添加输入框
        self.contrast_entry = ttk.Entry(param_frame, textvariable=self.contrast_str, width=5)
        self.contrast_entry.grid(row=7, column=2, padx=5, pady=5, sticky=tk.W)
        
        # 添加统一的应用参数按钮
        apply_button = ttk.Button(param_frame, text="应用全部参数", command=self.apply_all_parameters)
        apply_button.grid(row=8, column=0, columnspan=3, padx=5, pady=10, sticky=tk.E)
        
        # 输出设置
        output_frame = ttk.LabelFrame(self.right_panel, text="输出设置")
        output_frame.pack(fill=tk.X, padx=5, pady=10)
        
        # 结果图像路径
        ttk.Label(output_frame, text="输出路径:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        self.output_var = tk.StringVar(value="")
        ttk.Entry(output_frame, textvariable=self.output_var).grid(row=0, column=1, padx=5, pady=5, sticky=tk.W+tk.E)
        ttk.Button(output_frame, text="浏览...", command=self.browse_output).grid(row=0, column=2, padx=5, pady=5)
        
        # 数据文件路径
        ttk.Label(output_frame, text="数据路径:").grid(row=1, column=0, sticky=tk.W, padx=5, pady=5)
        self.data_var = tk.StringVar(value="")
        ttk.Entry(output_frame, textvariable=self.data_var).grid(row=1, column=1, padx=5, pady=5, sticky=tk.W+tk.E)
        ttk.Button(output_frame, text="浏览...", command=self.browse_data).grid(row=1, column=2, padx=5, pady=5)
        
        # 操作按钮
        buttons_frame = ttk.Frame(self.right_panel)
        buttons_frame.pack(fill=tk.X, padx=5, pady=20)

        ttk.Button(buttons_frame, text="打开图像", command=self.open_image).pack(side=tk.LEFT, padx=5, pady=5)
        ttk.Button(buttons_frame, text="运行检测", command=self.run_detection).pack(side=tk.LEFT, padx=5, pady=5)
        ttk.Button(buttons_frame, text="保存结果图像", command=self.save_result_image).pack(side=tk.LEFT, padx=5, pady=5)
        ttk.Button(buttons_frame, text="导出数据", command=self.save_data).pack(side=tk.LEFT, padx=5, pady=5)
        
        # 结果统计
        stats_frame = ttk.LabelFrame(self.right_panel, text="检测结果")
        stats_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(stats_frame, text="检测到的圆数量:").grid(row=0, column=0, sticky=tk.W, padx=5, pady=5)
        ttk.Label(stats_frame, textvariable=self.circle_count_var).grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
    
    def open_image(self):
        """打开图像文件"""
        # 获取文件路径
        file_path = filedialog.askopenfilename(
            title="选择图像",
            filetypes=[
                ("图像文件", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff"),
                ("所有文件", "*.*")
            ]
        )
        
        if not file_path:
            return
            
        try:
            # 保存文件路径
            self.input_path = file_path
            
            # 设置默认的输出路径 (图片名_result.jpg 和 图片名_result.csv)
            file_dir = os.path.dirname(file_path)
            file_name = os.path.splitext(os.path.basename(file_path))[0]
            self.output_path = os.path.join(file_dir, f"{file_name}_result.jpg")
            self.data_path = os.path.join(file_dir, f"{file_name}_result.csv")
            
            # 更新界面上的路径显示
            self.output_var.set(self.output_path)
            self.data_var.set(self.data_path)
            
            # 读取图像
            self.original_img = cv2.imread(file_path)
            
            if self.original_img is None:
                messagebox.showerror("错误", "无法读取图像文件，请检查格式是否支持")
                return
                
            # 清除之前的用户画圆
            self.clear_user_circle()
            
            # 应用亮度和对比度调整
            adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
            
            # 清除结果
            self.circles = []
            self.circles_real_size = []
            self.blurred_img = None
            self.edges_img = None
            self.result_img = None
            
            # 重置半径预览
            self.update_radius_preview()
            
            # 显示图像
            self.display_image(cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像")
            
            # 清除其他画布
            for canvas in [self.blur_canvas, self.edge_canvas, self.result_canvas]:
                canvas.delete("all")
                canvas.create_text(
                    canvas.winfo_width() // 2, 
                    canvas.winfo_height() // 2,
                    text="运行检测后将在此处显示结果",
                    font=("Arial", 14),
                    fill="gray"
                )
                
            # 清除数据视图
            for item in self.tree.get_children():
                self.tree.delete(item)
                
            # 切换到原始图像标签页
            self.tabs.select(0)
            
            # 更新状态
            self.status_bar.config(text=f"已加载图像: {os.path.basename(file_path)}")
            
        except Exception as e:
            messagebox.showerror("错误", f"打开图像时出错: {str(e)}")
    
    def update_brightness(self, switch_tab=True):
        """更新亮度预览"""
        if self.original_img is not None:
            # 保存当前选中的标签页
            current_tab = self.current_tab_index
            
            # 应用亮度和对比度调整
            adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
            
            # 转换为灰度图像用于显示
            if len(adjusted_img.shape) == 3:
                gray_img = cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2GRAY)
            else:
                gray_img = adjusted_img
                
            # 更新原始图像显示
            self.display_image(gray_img, self.orig_canvas, "原始图像 (亮度/对比度调整)")
            
            # 同时更新高斯模糊预览
            self.update_blur_preview(switch_tab=False)
            
            # 恢复到之前的标签页
            if not switch_tab:
                self.tabs.select(current_tab)

    def adjust_brightness(self, image):
        """调整图像亮度，使用LUT查找表实现非线性增益"""
        brightness = self.brightness_var.get()
        
        # 创建亮度变换查找表
        if brightness != 1.0:
            # 创建查找表
            lut = np.arange(0, 256, dtype=np.uint8)
            # 应用亮度系数
            lut = np.clip(lut * brightness, 0, 255).astype(np.uint8)
            
            # 如果是彩色图像
            if len(image.shape) == 3:
                # 分别处理每个通道
                result = cv2.LUT(image, lut)
            else:
                # 处理灰度图像
                result = cv2.LUT(image, lut)
            return result
        return image

    def adjust_brightness_contrast(self, image):
        """调整图像亮度和对比度，结合LUT增益和OpenCV对比度调整"""
        # 先应用亮度增益调整（基于LUT）
        image = self.adjust_brightness(image)
        
        # 再应用对比度调整（基于OpenCV）
        contrast = self.contrast_var.get()
        brightness = self.brightness_var.get()
        
        # 如果对比度和亮度都为1.0，不需要调整
        if contrast == 1.0 and brightness == 1.0:
            return image
            
        # 使用OpenCV的convertScaleAbs函数调整对比度和亮度
        # alpha: 对比度调整因子, beta: 亮度偏移量
        alpha = contrast  # 对比度控制（1.0为原始对比度）
        beta = (brightness - 1.0) * 50  # 保留亮度调整，但减小系数以避免过度调整
        
        # 应用对比度和亮度调整
        adjusted = cv2.convertScaleAbs(image, alpha=alpha, beta=beta)
        
        return adjusted

    def run_detection(self):
        """运行圆检测"""
        if self.original_img is None:
            messagebox.showinfo("提示", "请先打开一个图像文件")
            return
            
        # 先应用所有参数更改
        self.apply_all_parameters()
        
        # 更新状态
        self.status_bar.config(text="正在检测圆...")
        
        # 在单独的线程中运行检测，避免界面卡顿
        thread = threading.Thread(target=self.detect_circles_thread)
        thread.daemon = True
        thread.start()
    
    def detect_circles_thread(self):
        """在单独的线程中运行圆检测"""
        try:
            # 获取参数
            blur_kernel = self.blur_kernel_var.get()
            min_radius = self.min_radius_var.get()
            max_radius = self.max_radius_var.get()
            param1 = self.param1_var.get()
            param2 = self.param2_var.get()
            
            # 如果启用了用户画圆功能并且已经画了圆，优先使用用户画圆设置的半径范围
            if self.user_circle_enabled.get() and self.user_circle is not None:
                _, _, radius = self.user_circle
                min_radius = max(1, radius - self.user_circle_radius_offset)
                max_radius = radius + self.user_circle_radius_offset
                # 更新UI中的值
                self.root.after(0, lambda: self.min_radius_var.set(min_radius))
                self.root.after(0, lambda: self.max_radius_var.set(max_radius))

            # 应用亮度和对比度调整后的图像
            adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())

            # 确保核大小为奇数
            blur_kernel = blur_kernel if blur_kernel % 2 == 1 else blur_kernel + 1

            # 转换为灰度图像
            gray_img = cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2RGB) if len(adjusted_img.shape) == 3 else adjusted_img
            if len(gray_img.shape) == 3:
                gray_img = cv2.cvtColor(gray_img, cv2.COLOR_RGB2GRAY)
            
            # 预处理图像 - 高斯模糊
            self.blurred_img = cv2.GaussianBlur(gray_img, (blur_kernel, blur_kernel), 0)
            self.root.after(0, lambda: self.display_image(self.blurred_img, self.blur_canvas, "高斯模糊"))
            
            # 边缘检测
            self.edges_img = cv2.Canny(self.blurred_img, param1 // 2, param1)
            self.root.after(0, lambda: self.display_image(self.edges_img, self.edge_canvas, "边缘检测"))
            
            # 霍夫圆变换
            circles = cv2.HoughCircles(
                self.edges_img,
                cv2.HOUGH_GRADIENT,
                dp=1,  # 累加器的分辨率
                minDist=100,  # 圆心之间的最小距离
                param1=param1,  # Canny边缘检测的高阈值
                param2=param2,  # 累加器阈值
                minRadius=min_radius,
                maxRadius=max_radius
            )
            
            # 保存原始图像副本用于绘制
            result_img = self.original_img.copy()
            
            # 显示结果
            self.circles = []
            self.circles_real_size = []  # 确保清空之前的数据
            
            if circles is not None:
                # 四舍五入为整数
                circles = np.round(circles[0, :]).astype("int")
                
                # 保存圆数据
                for x, y, r in circles:
                    self.circles.append((x, y, r))
                
                # 计算实际物理尺寸
                self.calculate_real_size()
                
                # 确保circles和circles_real_size长度一致
                if len(self.circles) != len(self.circles_real_size):
                    self.root.after(0, lambda: self.status_bar.config(text="错误: 实际尺寸计算错误"))
                    return
                
                # 绘制检测到的圆
                for i, (x, y, r) in enumerate(self.circles):
                    # 绘制圆周
                    cv2.circle(result_img, (x, y), r, (0, 255, 0), 2)
                    # 绘制圆心
                    cv2.circle(result_img, (x, y), 2, (0, 0, 255), 3)
                    
                    # 获取实际半径（微米）
                    if i < len(self.circles_real_size):
                        r_real = round(self.circles_real_size[i][2], 2)
                        
                        # 添加圆的编号（使用醒目的颜色）
                        cv2.putText(result_img, f"#{i+1}", (x-20, y-r-10), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 255), 2)  # 使用亮紫色
                        
                        # 在圆上添加实际半径标注（微米）
                        cv2.putText(result_img, f"{r_real}μm", (x+5, y), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 165, 0), 2)  # 使用橙色
                
                # 如果启用了用户画圆功能并且已经画了圆，在结果图像中绘制用户画的圆
                if self.user_circle_enabled.get() and self.user_circle is not None:
                    uc_x, uc_y, uc_r = self.user_circle
                    # 绘制用户画的圆（作为参考）
                    cv2.circle(result_img, (uc_x, uc_y), uc_r, (255, 255, 0), 2)
                    # 绘制最小半径和最大半径
                    min_r = max(1, uc_r - self.user_circle_radius_offset)
                    max_r = uc_r + self.user_circle_radius_offset
                    cv2.circle(result_img, (uc_x, uc_y), min_r, (0, 0, 255), 1)
                    cv2.circle(result_img, (uc_x, uc_y), max_r, (255, 0, 0), 1)
                    # 标注这是用户设定的检测范围
                    cv2.putText(result_img, "Target Radius", (uc_x - 100, uc_y - max_r - 20),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)
                
                # 更新状态
                self.root.after(0, lambda: self.circle_count_var.set(str(len(circles))))
                self.root.after(0, lambda: self.status_bar.config(text=f"检测完成: 找到 {len(circles)} 个圆"))
            else:
                # 更新状态
                self.root.after(0, lambda: self.circle_count_var.set("0"))
                self.root.after(0, lambda: self.status_bar.config(text="检测完成: 未找到圆"))
            
            # 更新结果图像
            self.result_img = result_img
            self.root.after(0, lambda: self.display_image(cv2.cvtColor(result_img, cv2.COLOR_BGR2RGB), self.result_canvas, "检测结果"))
            
            # 更新数据视图
            self.root.after(0, self.update_data_view)
            
            # 切换到结果选项卡
            self.root.after(0, lambda: self.tabs.select(3))
            
        except Exception as e:
            import traceback
            traceback_str = traceback.format_exc()
            print(traceback_str)  # 打印详细的错误信息
            error_msg = str(e)
            self.root.after(0, lambda error=error_msg: messagebox.showerror("错误", f"检测圆时出错: {error}\n\n{traceback_str}"))
            self.root.after(0, lambda error=error_msg: self.status_bar.config(text=f"错误: {error}"))
    
    def update_data_view(self):
        """更新数据视图"""
        # 清除当前表格数据
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # 添加新数据
        if len(self.circles) > 0:
            # 先计算实际尺寸
            pixel_to_micron = self.calculate_real_size()
            
            for i, ((x, y, r), (x_real, y_real, r_real)) in enumerate(zip(self.circles, self.circles_real_size)):
                # 保留两位小数
                x_real = round(x_real, 2)
                y_real = round(y_real, 2)
                r_real = round(r_real, 2)
                self.tree.insert("", tk.END, values=(i + 1, x, y, r, x_real, y_real, r_real))
                
        # 切换到数据选项卡
        # self.tabs.select(4)
    
    def display_image(self, img, canvas, title=None):
        """在画布上显示图像"""
        # 清除画布
        canvas.delete("all")
        
        # 获取画布大小
        canvas_width = canvas.winfo_width()
        canvas_height = canvas.winfo_height()
        
        # 确保画布大小合理
        if canvas_width < 10:
            canvas_width = 600
        if canvas_height < 10:
            canvas_height = 400
            
        # 调整图像大小以适应画布
        h, w = img.shape[:2]
        aspect_ratio = w / h
        
        if canvas_width / canvas_height > aspect_ratio:
            new_height = canvas_height
            new_width = int(new_height * aspect_ratio)
        else:
            new_width = canvas_width
            new_height = int(new_width / aspect_ratio)
        
        # 调整图像大小
        resized_img = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_AREA)
        
        # 转换为PIL图像
        if len(resized_img.shape) == 2:  # 灰度图像
            pil_img = Image.fromarray(resized_img)
        else:  # 彩色图像
            pil_img = Image.fromarray(resized_img)
        
        # 转换为PhotoImage
        photo = ImageTk.PhotoImage(pil_img)
        
        # 保存引用以防止垃圾回收
        canvas.image = photo
        
        # 计算图像在画布上的位置，确保居中显示
        x_pos = max(0, (canvas_width - new_width) // 2)
        y_pos = max(0, (canvas_height - new_height) // 2)
        
        # 在画布上显示图像
        canvas.create_image(x_pos, y_pos, anchor=tk.NW, image=photo)
        
        # 添加标题
        if title:
            canvas.create_text(canvas_width // 2, 20, text=title, font=("Arial", 12, "bold"), fill="black")
    
    def save_result_image(self):
        """保存结果图像"""
        if self.result_img is None:
            messagebox.showinfo("提示", "请先运行检测")
            return
            
        output_path = self.output_var.get()
        if not output_path:
            output_path = filedialog.asksaveasfilename(
                title="保存结果图像",
                defaultextension=".jpg",
                filetypes=[
                    ("JPEG 图像", "*.jpg *.jpeg"),
                    ("PNG 图像", "*.png"),
                    ("所有文件", "*.*")
                ]
            )
            if not output_path:
                return
            self.output_var.set(output_path)
            self.output_path = output_path
        
        try:
            cv2.imwrite(output_path, self.result_img)
            self.status_bar.config(text=f"已保存结果图像到: {output_path}")
            messagebox.showinfo("成功", f"已保存结果图像到:\n{output_path}")
        except Exception as e:
            messagebox.showerror("错误", f"保存结果图像时出错: {str(e)}")
    
    def save_data(self):
        """保存检测到的圆数据"""
        if len(self.circles) == 0:
            messagebox.showinfo("提示", "没有检测到圆或尚未运行检测")
            return
            
        data_path = self.data_var.get()
        if not data_path:
            data_path = filedialog.asksaveasfilename(
                title="保存检测数据",
                defaultextension=".csv",
                filetypes=[
                    ("CSV 文件", "*.csv"),
                    ("所有文件", "*.*")
                ]
            )
            if not data_path:
                return
            self.data_var.set(data_path)
            self.data_path = data_path
        
        try:
            with open(data_path, 'w') as f:
                f.write("圆心X(像素),圆心Y(像素),半径(像素),圆心X(微米),圆心Y(微米),半径(微米)\n")
                for (x, y, r), (x_real, y_real, r_real) in zip(self.circles, self.circles_real_size):
                    # 保留两位小数
                    x_real = round(x_real, 2)
                    y_real = round(y_real, 2)
                    r_real = round(r_real, 2)
                    f.write(f"{x},{y},{r},{x_real},{y_real},{r_real}\n")
            
            self.status_bar.config(text=f"已保存圆数据到: {data_path}")
            messagebox.showinfo("成功", f"已保存圆数据到:\n{data_path}")
        except Exception as e:
            messagebox.showerror("错误", f"保存圆数据时出错: {str(e)}")
    
    def browse_output(self):
        """浏览输出图像路径"""
        output_path = filedialog.asksaveasfilename(
            title="设置输出图像路径",
            defaultextension=".jpg",
            filetypes=[
                ("JPEG 图像", "*.jpg *.jpeg"),
                ("PNG 图像", "*.png"),
                ("所有文件", "*.*")
            ]
        )
        if output_path:
            self.output_var.set(output_path)
    
    def browse_data(self):
        """浏览数据文件路径"""
        data_path = filedialog.asksaveasfilename(
            title="设置数据输出路径",
            defaultextension=".csv",
            filetypes=[
                ("CSV 文件", "*.csv"),
                ("所有文件", "*.*")
            ]
        )
        if data_path:
            self.data_var.set(data_path)
    
    def reset_parameters(self):
        """重置所有参数到默认值"""
        # 弹出确认对话框
        if not messagebox.askyesno("确认", "确定要重置所有参数到默认值吗?"):
            return
            
        # 重置参数
        self.blur_kernel_var.set(9)
        self.min_radius_var.set(10)
        self.max_radius_var.set(100)
        self.param1_var.set(100)
        self.param2_var.set(15)
        self.brightness_var.set(0)
        self.contrast_var.set(1.0)
        self.field_width_var.set(1400)
        
        # 更新视场宽度
        self.field_width = 1400
        
        # 重置用户画圆功能
        self.user_circle_enabled.set(False)
        self.user_circle_radius_offset = 10
        self.radius_offset_var.set(10)
        self.clear_user_circle()
        # 解绑鼠标事件
        self.orig_canvas.unbind("<ButtonPress-1>")
        self.orig_canvas.unbind("<B1-Motion>")
        self.orig_canvas.unbind("<ButtonRelease-1>")
        
        # 如果有图像，更新预览
        if self.original_img is not None:
            # 应用亮度和对比度调整
            adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
            
            # 显示原始图像
            self.display_image(cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像")
            
            # 更新高斯模糊预览
            self.update_blur_preview(switch_tab=False)
            
            # 更新边缘检测预览
            self.update_edge_preview(switch_tab=False)
            
            # 更新半径预览
            self.update_radius_preview()
        
        # 更新状态
        self.status_bar.config(text="已重置所有参数到默认值")
    
    def clear_result_display(self):
        """清除结果显示"""
        self.result_img = None
        self.blurred_img = None
        self.edges_img = None
        self.circles = None
        self.circles_real_size = []
        self.canvas_circles = []
        self.circle_count_var.set("0")
        
        # 清除所有图像画布
        for canvas in [self.blur_canvas, self.edge_canvas, self.result_canvas]:
            canvas.delete("all")
            canvas.create_text(
                canvas.winfo_reqwidth() // 2, 
                canvas.winfo_reqheight() // 2,
                text="运行检测后将在此处显示结果",
                font=("Arial", 14),
                fill="gray"
            )
        
        # 清除数据视图
        for item in self.tree.get_children():
            self.tree.delete(item)
    
    def show_help(self):
        """显示帮助信息"""
        help_text = """圆形检测工具使用说明:

1. 打开图像: 点击"打开图像"按钮或使用"文件"菜单选择一张图像。

2. 调整参数:
   - 视场宽度: 输入实际视场宽度（单位：微米），默认1400微米
   - 高斯模糊核大小: 控制模糊程度，必须是奇数（调整时会实时显示效果）
   - 最小半径: 指定要检测的圆的最小半径
   - 最大半径: 指定要检测的圆的最大半径
   - 边缘检测参数: 控制边缘检测的灵敏度（调整时会实时显示效果）
   - 累加器阈值: 控制检测灵敏度，较低的值会检测出更多圆
   - 亮度增益: 调整图像的亮度（调整时会实时显示效果）
   - 对比度: 调整图像的对比度（调整时会实时显示效果）

3. 运行检测: 点击"运行检测"按钮开始分析图像

4. 查看结果:
   - "高斯模糊"选项卡显示模糊后的图像
   - "边缘检测"选项卡显示边缘检测后的图像
   - "检测结果"选项卡显示标记了所有检测到的圆的图像
   - "数据视图"选项卡以表格形式显示圆的坐标和半径（像素和微米单位）

5. 交互操作:
   - 点击检测结果图像中的圆，可以查看该圆的详细信息
   - 点击圆后，相应的数据会在数据视图中被高亮显示

6. 保存结果:
   - 点击"保存结果图像"保存带有标记的图像
   - 点击"导出数据"将圆的数据（像素和微米单位）保存为CSV文件
"""
        messagebox.showinfo("使用说明", help_text)
    
    def show_about(self):
        """显示关于信息"""
        about_text = """圆形检测工具

版本: 1.8.4

这个程序使用OpenCV的霍夫变换算法来检测图像中的圆形。

功能特点:
- 修复了图像显示区域错误的问题，确保图像正确居中显示
- 优化了窗口大小调整时的图像刷新逻辑
- 改进了画布点击事件处理，使圆形选择更加准确
- 添加了用户画圆设置检测半径范围功能
- 添加了参数配置保存和加载功能
- 优化了图像缩放算法，使用INTER_AREA提高显示质量
- 添加了视场宽度设置，支持将像素单位转换为微米单位
- 添加了检测结果中圆的点击交互功能
- 支持在数据视图和导出数据中显示微米单位的结果
- 添加了亮度增益功能与对比度调整功能
- 实现了右侧参数面板的滚动条功能
- 为参数提供了直接输入框，实现精确调整
- 改进了保存结果功能，默认使用源图像目录和名称
- 优化了参数设置界面，添加统一的应用参数按钮
- 改进了参数输入体验，解决了输入过程中的数值限制问题

使用方法:
- 加载并显示图像
- 调整检测参数
- 应用参数并保存常用参数配置
- 检测和标记圆形
- 保存结果和数据
- 友好的图形用户界面
"""
        messagebox.showinfo("关于", about_text)

    def update_field_width(self):
        """更新视场宽度并重新计算实际尺寸"""
        try:
            new_width = float(self.field_width_var.get())
            if new_width <= 0:
                messagebox.showerror("错误", "视场宽度必须为正数")
                self.field_width_var.set(self.field_width)
                return
                
            self.field_width = new_width
            
            # 如果已经检测过圆，重新计算并更新数据视图
            if self.circles:
                self.calculate_real_size()
                self.update_data_view()
                
            self.status_bar.config(text=f"视场宽度已更新为: {self.field_width} 微米")
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数字")
            self.field_width_var.set(self.field_width)
    
    def calculate_real_size(self):
        """计算圆的实际物理尺寸（微米）"""
        if len(self.circles) == 0 or self.original_img is None:
            return
            
        # 计算像素到微米的换算比例
        img_width = self.original_img.shape[1]  # 图像宽度（像素）
        pixel_to_micron = self.field_width / img_width
        
        # 转换每个圆的坐标和半径
        self.circles_real_size = []
        for x, y, r in self.circles:
            x_real = x * pixel_to_micron
            y_real = y * pixel_to_micron
            r_real = r * pixel_to_micron
            self.circles_real_size.append((x_real, y_real, r_real))
            
        return pixel_to_micron

    def canvas_click(self, event):
        """处理画布上的点击事件，显示点击位置附近的圆信息"""
        if len(self.circles) == 0 or len(self.circles_real_size) == 0:
            return
            
        # 获取画布大小和原始图像大小
        canvas_width = self.result_canvas.winfo_width()
        canvas_height = self.result_canvas.winfo_height()
        
        if self.original_img is None:
            return
            
        img_height, img_width = self.original_img.shape[:2]
        
        # 计算缩放比例
        if canvas_width / canvas_height > img_width / img_height:
            scale = canvas_height / img_height
            new_height = canvas_height
            new_width = int(img_width * scale)
        else:
            scale = canvas_width / img_width
            new_width = canvas_width
            new_height = int(img_height * scale)
        
        # 计算图像在画布上的实际尺寸
        display_width = new_width
        display_height = new_height
        
        # 计算图像的左上角坐标
        offset_x = max(0, (canvas_width - display_width) // 2)
        offset_y = max(0, (canvas_height - display_height) // 2)
        
        # 将画布坐标转换为图像坐标
        if event.x < offset_x or event.x > offset_x + display_width or \
           event.y < offset_y or event.y > offset_y + display_height:
            return  # 点击位置在图像外
        
        img_x = int((event.x - offset_x) / scale)
        img_y = int((event.y - offset_y) / scale)
        
        # 查找最近的圆
        closest_circle = None
        min_distance = float('inf')
        closest_index = -1
        
        for i, (x, y, r) in enumerate(self.circles):
            # 计算点击位置与圆心的距离
            distance = ((x - img_x) ** 2 + (y - img_y) ** 2) ** 0.5
            
            # 如果点击在圆内或靠近圆周
            if distance <= r + 10:  # 允许10像素的误差
                if distance < min_distance:
                    min_distance = distance
                    closest_circle = (x, y, r)
                    closest_index = i
        
        # 如果找到最近的圆，显示信息
        if closest_circle:
            x, y, r = closest_circle
            x_real, y_real, r_real = self.circles_real_size[closest_index]
            
            # 保留两位小数
            x_real = round(x_real, 2)
            y_real = round(y_real, 2)
            r_real = round(r_real, 2)
            
            # 在状态栏显示信息
            self.status_bar.config(text=f"圆 #{closest_index+1}: 圆心=({x}, {y})像素, ({x_real}, {y_real})微米; 半径={r}像素, {r_real}微米")
            
            # 在TreeView中高亮选中的圆
            self.tree.selection_set(self.tree.get_children()[closest_index])
            self.tree.focus(self.tree.get_children()[closest_index])
            self.tree.see(self.tree.get_children()[closest_index])
            
            # 显示弹窗而不是切换到数据视图标签页
            self.show_circle_popup(closest_index, x, y, r, x_real, y_real, r_real)
    
    def show_circle_popup(self, index, x, y, r, x_real, y_real, r_real):
        """显示圆的详细信息弹窗"""
        # 检查是否已经存在弹窗，如果存在则关闭
        if hasattr(self, 'circle_popup') and self.circle_popup.winfo_exists():
            self.circle_popup.destroy()
        
        # 创建新弹窗
        self.circle_popup = tk.Toplevel(self.root)
        self.circle_popup.title(f"圆 #{index+1} 信息")
        self.circle_popup.geometry("350x320")  # 调整高度以确保内容完整显示
        self.circle_popup.resizable(False, False)
        self.circle_popup.attributes('-topmost', True)  # 保持在最前面
        
        # 创建信息标签
        info_frame = ttk.Frame(self.circle_popup, padding=10)
        info_frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(info_frame, text=f"圆 #{index+1}", font=("Arial", 12, "bold")).pack(pady=5)  # 减小标题字体
        
        # 创建两列布局
        pixel_frame = ttk.LabelFrame(info_frame, text="像素坐标", padding=8)  # 减小内边距
        pixel_frame.pack(fill=tk.X, pady=5)  # 减小外边距
        
        ttk.Label(pixel_frame, text=f"圆心 X: {x}", font=("Arial", 10)).grid(row=0, column=0, sticky=tk.W, padx=5, pady=1)  # 减小字体和间距
        ttk.Label(pixel_frame, text=f"圆心 Y: {y}", font=("Arial", 10)).grid(row=1, column=0, sticky=tk.W, padx=5, pady=1)
        ttk.Label(pixel_frame, text=f"半径: {r}", font=("Arial", 10)).grid(row=2, column=0, sticky=tk.W, padx=5, pady=1)
        
        micron_frame = ttk.LabelFrame(info_frame, text="实际尺寸(微米)", padding=8)  # 减小内边距
        micron_frame.pack(fill=tk.X, pady=5)  # 减小外边距
        
        ttk.Label(micron_frame, text=f"圆心 X: {x_real}", font=("Arial", 10)).grid(row=0, column=0, sticky=tk.W, padx=5, pady=1)  # 减小字体和间距
        ttk.Label(micron_frame, text=f"圆心 Y: {y_real}", font=("Arial", 10)).grid(row=1, column=0, sticky=tk.W, padx=5, pady=1)
        ttk.Label(micron_frame, text=f"半径: {r_real}", font=("Arial", 10)).grid(row=2, column=0, sticky=tk.W, padx=5, pady=1)
        
        # 添加关闭按钮
        button_frame = ttk.Frame(self.circle_popup)
        button_frame.pack(pady=8)  # 减小外边距
        ttk.Button(button_frame, text="关闭", command=self.circle_popup.destroy, width=10).pack()  # 调整按钮宽度

    def update_blur_preview(self, switch_tab=True):
        """更新高斯模糊预览"""
        if self.original_img is None:
            return
            
        # 保存当前选中的标签页
        current_tab = self.current_tab_index
        
        # 获取最新的高斯模糊参数
        blur_kernel = self.blur_kernel_var.get()
        # 确保核大小为奇数
        blur_kernel = blur_kernel if blur_kernel % 2 == 1 else blur_kernel + 1
            
        # 应用亮度和对比度调整
        adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
        
        # 转换为灰度图像
        gray_img = cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2RGB) if len(adjusted_img.shape) == 3 else adjusted_img
        if len(gray_img.shape) == 3:
            gray_img = cv2.cvtColor(gray_img, cv2.COLOR_RGB2GRAY)
            
        # 应用高斯模糊
        self.blurred_img = cv2.GaussianBlur(gray_img, (blur_kernel, blur_kernel), 0)
        
        # 更新高斯模糊预览
        self.display_image(self.blurred_img, self.blur_canvas, "高斯模糊")
        
        # 如果需要切换到高斯模糊标签页，则切换
        if switch_tab:
            self.tabs.select(1)
        else:
            # 恢复到之前的标签页
            self.tabs.select(current_tab)
        
        # 如果有边缘检测结果，也更新边缘检测预览
        if self.param1_var.get() > 0:
            self.update_edge_preview(switch_tab=False)
    
    def update_edge_preview(self, switch_tab=True):
        """更新边缘检测预览"""
        if self.original_img is None or self.blurred_img is None:
            return
            
        # 保存当前选中的标签页
        current_tab = self.current_tab_index
        
        # 获取最新的边缘检测参数
        param1 = self.param1_var.get()
        
        # 应用边缘检测
        self.edges_img = cv2.Canny(self.blurred_img, param1 // 2, param1)
        
        # 更新边缘检测预览
        self.display_image(self.edges_img, self.edge_canvas, "边缘检测")
        
        # 如果需要切换到边缘检测标签页，则切换
        if switch_tab:
            self.tabs.select(2)
        else:
            # 恢复到之前的标签页
            self.tabs.select(current_tab)

    def update_radius_preview(self, switch_tab=True):
        """更新半径预览"""
        if self.original_img is None:
            return
        
        # 保存当前选中的标签页
        current_tab = self.current_tab_index
        
        # 获取最小和最大半径
        min_radius = self.min_radius_var.get()
        max_radius = self.max_radius_var.get()
        
        # 创建原始图像的副本
        preview_img = self.original_img.copy()
        
        # 获取图像的中心点
        h, w = preview_img.shape[:2]
        center_x, center_y = w // 2, h // 2
        
        # 在图像中心绘制两个表示最小和最大半径的圆
        cv2.circle(preview_img, (center_x, center_y), min_radius, (0, 0, 255), 2)  # 红色圆表示最小半径
        cv2.circle(preview_img, (center_x, center_y), max_radius, (255, 0, 0), 2)  # 蓝色圆表示最大半径
        
        # 添加标签
        cv2.putText(preview_img, f"r= {min_radius}", (center_x - min_radius, center_y - min_radius - 10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(preview_img, f"R= {max_radius}", (center_x - max_radius, center_y - max_radius - 30), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
        
        # 更新原始图像显示
        self.display_image(cv2.cvtColor(preview_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "半径范围预览")
        
        # 更新状态栏
        self.status_bar.config(text=f"半径范围预览: 最小半径 = {min_radius}, 最大半径 = {max_radius}")
        
        # 切换到原始图像标签页以显示预览
        if switch_tab:
            self.tabs.select(0)
        else:
            # 恢复到之前的标签页
            self.tabs.select(current_tab)

    def on_tab_changed(self, event):
        """当标签页切换时记录当前标签页索引"""
        self.current_tab_index = self.tabs.index(self.tabs.select())

    def update_contrast(self, switch_tab=True):
        """更新对比度预览"""
        if self.original_img is not None:
            # 保存当前选中的标签页
            current_tab = self.current_tab_index
            
            # 应用亮度和对比度调整
            adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
            
            # 转换为灰度图像用于显示
            if len(adjusted_img.shape) == 3:
                gray_img = cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2GRAY)
            else:
                gray_img = adjusted_img
                
            # 更新原始图像显示
            self.display_image(gray_img, self.orig_canvas, "原始图像 (亮度/对比度调整)")
            
            # 同时更新高斯模糊预览
            self.update_blur_preview(switch_tab=False)
            
            # 恢复到之前的标签页
            if not switch_tab:
                self.tabs.select(current_tab)

    def save_param_config(self):
        """保存当前参数配置"""
        # 如果没有配置，先加载已保存的配置
        if not self.param_configs:
            self._load_configs_from_file()
        
        # 获取当前所有参数
        current_config = {
            "blur_kernel": self.blur_kernel_var.get(),
            "min_radius": self.min_radius_var.get(),
            "max_radius": self.max_radius_var.get(),
            "param1": self.param1_var.get(),
            "param2": self.param2_var.get(),
            "brightness": self.brightness_var.get(),
            "contrast": self.contrast_var.get(),
            "field_width": self.field_width_var.get(),
            "user_circle_enabled": self.user_circle_enabled.get(),
            "user_circle_radius_offset": self.user_circle_radius_offset,
            "user_circle": self.user_circle
        }
        
        # 创建对话框让用户输入配置名称
        dialog = tk.Toplevel(self.root)
        dialog.title("保存参数配置")
        dialog.geometry("400x300")
        dialog.resizable(False, False)
        dialog.attributes('-topmost', True)
        dialog.grab_set()  # 模态对话框
        
        # 创建输入框架
        input_frame = ttk.LabelFrame(dialog, text="配置名称")
        input_frame.pack(padx=10, pady=10, fill=tk.X)
        
        ttk.Label(input_frame, text="请输入配置名称:").pack(padx=5, pady=5, anchor=tk.W)
        
        # 配置名称输入框
        name_var = tk.StringVar()
        name_entry = ttk.Entry(input_frame, textvariable=name_var, width=30)
        name_entry.pack(padx=5, pady=5, fill=tk.X)
        name_entry.focus_set()  # 设置焦点
        
        # 已保存的配置列表
        list_frame = ttk.LabelFrame(dialog, text="已保存的配置")
        list_frame.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        # 创建列表和滚动条
        listbox = tk.Listbox(list_frame, width=50, height=8)
        listbox.pack(side=tk.LEFT, padx=5, pady=5, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.config(yscrollcommand=scrollbar.set)
        
        # 添加已保存的配置名称到列表
        for name in self.param_configs.keys():
            listbox.insert(tk.END, name)
            
        # 当选择列表中的项目时，将其名称填入输入框
        def on_select(event):
            selected_idx = listbox.curselection()
            if selected_idx:
                selected_name = listbox.get(selected_idx[0])
                name_var.set(selected_name)
                
        listbox.bind('<<ListboxSelect>>', on_select)
        
        # 添加按钮框架
        button_frame = ttk.Frame(dialog)
        button_frame.pack(padx=10, pady=10, fill=tk.X)
        
        def on_save():
            config_name = name_var.get().strip()
            if not config_name:
                messagebox.showwarning("警告", "请输入配置名称")
                return
                
            # 检查是否覆盖现有配置
            if config_name in self.param_configs:
                if not messagebox.askyesno("确认覆盖", f"配置 '{config_name}' 已存在，是否覆盖?"):
                    return
            
            # 保存配置
            self.param_configs[config_name] = current_config
            
            # 保存到文件
            self._save_configs_to_file()
            
            # 更新状态
            self.status_bar.config(text=f"已保存参数配置: {config_name}")
            
            # 关闭对话框
            dialog.destroy()
            
            # 显示成功消息
            messagebox.showinfo("成功", f"已保存参数配置: {config_name}")
        
        def on_cancel():
            dialog.destroy()
        
        # 创建样式以突出显示保存按钮
        save_style = ttk.Style()
        save_style.configure("Save.TButton", font=("Arial", 10, "bold"))
        
        # 使用更醒目的保存按钮
        save_button = ttk.Button(button_frame, text="保存", command=on_save, style="Save.TButton", width=15)
        save_button.pack(side=tk.LEFT, padx=10, pady=5)
        ttk.Button(button_frame, text="取消", command=on_cancel, width=10).pack(side=tk.RIGHT, padx=10)
        
        # 绑定回车键到保存功能
        def on_enter(event):
            on_save()
            
        name_entry.bind("<Return>", on_enter)
        dialog.bind("<Return>", on_enter)
        
        # 等待对话框关闭
        dialog.wait_window()

    def load_param_config(self):
        """加载参数配置"""
        # 如果没有配置，先加载已保存的配置
        if not self.param_configs:
            self._load_configs_from_file()
        
        # 如果仍然没有配置，提示用户
        if not self.param_configs:
            messagebox.showinfo("提示", "没有可用的参数配置，请先保存一个配置。")
            return
        
        # 让用户选择配置
        config_names = list(self.param_configs.keys())
        
        # 创建选择对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("选择参数配置")
        dialog.geometry("300x250")
        dialog.resizable(False, False)
        dialog.attributes('-topmost', True)
        dialog.grab_set()  # 模态对话框
        
        # 创建选择列表
        ttk.Label(dialog, text="选择要加载的参数配置:", font=("Arial", 12)).pack(pady=10)
        
        listbox = tk.Listbox(dialog, width=40, height=10)
        listbox.pack(padx=10, pady=5, fill=tk.BOTH, expand=True)
        
        # 添加配置名称到列表
        for name in config_names:
            listbox.insert(tk.END, name)
        
        # 选择第一项
        if len(config_names) > 0:
            listbox.selection_set(0)
        
        # 添加双击事件处理
        def on_double_click(event):
            selected_idx = listbox.curselection()
            if selected_idx:
                selected_name = config_names[selected_idx[0]]
                self._apply_config(selected_name)
                dialog.destroy()
        
        listbox.bind('<Double-1>', on_double_click)
        
        # 添加按钮
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)
        
        def on_load():
            selected_idx = listbox.curselection()
            if selected_idx:
                selected_name = config_names[selected_idx[0]]
                self._apply_config(selected_name)
                dialog.destroy()
            else:
                messagebox.showinfo("提示", "请选择一个配置")
        
        def on_cancel():
            dialog.destroy()
        
        ttk.Button(button_frame, text="加载", command=on_load).pack(side=tk.LEFT, padx=10)
        ttk.Button(button_frame, text="取消", command=on_cancel).pack(side=tk.LEFT, padx=10)
        
        # 等待对话框关闭
        dialog.wait_window()

    def manage_configs(self):
        """管理参数配置"""
        # 如果没有配置，先加载已保存的配置
        if not self.param_configs:
            self._load_configs_from_file()
        
        # 如果仍然没有配置，提示用户
        if not self.param_configs:
            messagebox.showinfo("提示", "没有可用的参数配置，请先保存一个配置。")
            return
        
        # 创建管理对话框
        dialog = tk.Toplevel(self.root)
        dialog.title("管理参数配置")
        dialog.geometry("400x300")
        dialog.resizable(False, False)
        dialog.attributes('-topmost', True)
        dialog.grab_set()  # 模态对话框
        
        # 创建列表框架
        list_frame = ttk.LabelFrame(dialog, text="已保存的配置")
        list_frame.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        
        # 创建列表和滚动条
        listbox = tk.Listbox(list_frame, width=50, height=10)
        listbox.pack(side=tk.LEFT, padx=5, pady=5, fill=tk.BOTH, expand=True)
        
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        listbox.config(yscrollcommand=scrollbar.set)
        
        # 添加配置名称到列表
        config_names = list(self.param_configs.keys())
        for name in config_names:
            listbox.insert(tk.END, name)
        
        # 如果有配置，默认选中第一项
        if len(config_names) > 0:
            listbox.selection_set(0)
            
        # 添加双击事件处理
        def on_double_click(event):
            selected_idx = listbox.curselection()
            if selected_idx:
                selected_name = config_names[selected_idx[0]]
                self._apply_config(selected_name)
                dialog.destroy()
                
        listbox.bind('<Double-1>', on_double_click)
        
        # 添加按钮框架
        button_frame = ttk.Frame(dialog)
        button_frame.pack(padx=10, pady=10, fill=tk.X)
        
        def on_delete():
            selected_idx = listbox.curselection()
            if selected_idx:
                selected_name = config_names[selected_idx[0]]
                if messagebox.askyesno("确认删除", f"确定要删除配置 '{selected_name}' 吗?"):
                    # 删除配置
                    del self.param_configs[selected_name]
                    # 更新文件
                    self._save_configs_to_file()
                    # 更新列表
                    listbox.delete(selected_idx)
                    # 更新配置名称列表
                    config_names.pop(selected_idx[0])
                    # 更新状态
                    self.status_bar.config(text=f"已删除参数配置: {selected_name}")
            else:
                messagebox.showinfo("提示", "请选择一个配置")
        
        def on_rename():
            selected_idx = listbox.curselection()
            if selected_idx:
                old_name = config_names[selected_idx[0]]
                new_name = simpledialog.askstring("重命名配置", "请输入新名称:", initialvalue=old_name)
                if new_name and new_name != old_name:
                    # 重命名配置
                    self.param_configs[new_name] = self.param_configs[old_name]
                    del self.param_configs[old_name]
                    # 更新文件
                    self._save_configs_to_file()
                    # 更新列表
                    listbox.delete(selected_idx)
                    listbox.insert(selected_idx, new_name)
                    # 更新配置名称列表
                    config_names[selected_idx[0]] = new_name
                    # 更新状态
                    self.status_bar.config(text=f"已重命名参数配置: {old_name} -> {new_name}")
            else:
                messagebox.showinfo("提示", "请选择一个配置")
        
        def on_load():
            selected_idx = listbox.curselection()
            if selected_idx:
                selected_name = config_names[selected_idx[0]]
                self._apply_config(selected_name)
                dialog.destroy()
            else:
                messagebox.showinfo("提示", "请选择一个配置")
        
        def on_close():
            dialog.destroy()
        
        # 添加按钮
        ttk.Button(button_frame, text="加载", command=on_load).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="重命名", command=on_rename).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="删除", command=on_delete).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="关闭", command=on_close).pack(side=tk.RIGHT, padx=5)

    def _apply_config(self, config_name):
        """应用参数配置"""
        if config_name not in self.param_configs:
            messagebox.showerror("错误", f"找不到配置: {config_name}")
            return
        
        config = self.param_configs[config_name]
        
        # 应用参数
        self.blur_kernel_var.set(config["blur_kernel"])
        self.blur_kernel_str.set(str(config["blur_kernel"]))
        
        self.min_radius_var.set(config["min_radius"])
        self.min_radius_str.set(str(config["min_radius"]))
        
        self.max_radius_var.set(config["max_radius"])
        self.max_radius_str.set(str(config["max_radius"]))
        
        self.param1_var.set(config["param1"])
        self.param1_str.set(str(config["param1"]))
        
        self.param2_var.set(config["param2"])
        self.param2_str.set(str(config["param2"]))
        
        self.brightness_var.set(config["brightness"])
        self.brightness_str.set(str(config["brightness"]))
        
        self.contrast_var.set(config["contrast"])
        self.contrast_str.set(str(config["contrast"]))
        
        self.field_width_var.set(config["field_width"])
        self.field_width_str.set(str(config["field_width"]))
        
        # 应用用户画圆参数（如果存在）
        if "user_circle_enabled" in config:
            self.user_circle_enabled.set(config["user_circle_enabled"])
            # 触发用户画圆功能的开关
            self.toggle_user_circle()
        
        if "user_circle_radius_offset" in config:
            self.user_circle_radius_offset = config["user_circle_radius_offset"]
            self.radius_offset_var.set(self.user_circle_radius_offset)
            self.radius_offset_str.set(str(self.user_circle_radius_offset))
        
        if "user_circle" in config and config["user_circle"] is not None:
            self.user_circle = config["user_circle"]
            # 如果有原始图像，重新绘制用户画的圆
            if self.original_img is not None and self.user_circle_enabled.get():
                uc_x, uc_y, uc_r = self.user_circle
                min_r = max(1, uc_r - self.user_circle_radius_offset)
                max_r = uc_r + self.user_circle_radius_offset
                
                # 绘制最终的圆
                final_img = self.original_img.copy()
                cv2.circle(final_img, (uc_x, uc_y), uc_r, (0, 255, 0), 2)
                cv2.circle(final_img, (uc_x, uc_y), 2, (0, 0, 255), -1)
                # 绘制最小半径圆
                cv2.circle(final_img, (uc_x, uc_y), min_r, (0, 0, 255), 1)
                # 绘制最大半径圆
                cv2.circle(final_img, (uc_x, uc_y), max_r, (255, 0, 0), 1)
                
                # 显示半径信息
                cv2.putText(final_img, f"r = {uc_r}", (uc_x + uc_r + 10, uc_y), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                cv2.putText(final_img, f"min_r = {min_r}", (uc_x - 150, uc_y - uc_r - 10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                cv2.putText(final_img, f"max_r = {max_r}", (uc_x - 150, uc_y + uc_r + 20), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                
                # 更新显示
                self.display_image(cv2.cvtColor(final_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像 (已设置检测半径)")
                
                # 更新最小半径和最大半径滑块
                self.update_radius_from_user_circle()
        
        # 更新视场宽度
        self.field_width = config["field_width"]
        
        # 如果有图像，更新预览
        if self.original_img is not None:
            # 应用亮度和对比度调整
            adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
            
            # 如果没有用户画的圆，显示原始图像
            if not self.user_circle_enabled.get() or self.user_circle is None:
                # 更新原始图像显示
                self.display_image(cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像 (亮度/对比度调整)")
            
            # 更新高斯模糊预览
            self.update_blur_preview(switch_tab=False)
        
        # 更新状态
        self.status_bar.config(text=f"已加载参数配置: {config_name}")
        messagebox.showinfo("成功", f"已加载参数配置: {config_name}")

    def _save_configs_to_file(self):
        """保存参数配置到文件"""
        try:
            # 获取程序所在目录
            app_dir = os.path.dirname(os.path.abspath(__file__))
            config_file = os.path.join(app_dir, "circle_detector_configs.json")
            
            # 保存配置
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(self.param_configs, f, ensure_ascii=False, indent=2)
        except Exception as e:
            messagebox.showerror("错误", f"保存配置文件时出错: {str(e)}")

    def _load_configs_from_file(self):
        """从文件加载参数配置"""
        try:
            # 获取程序所在目录
            app_dir = os.path.dirname(os.path.abspath(__file__))
            config_file = os.path.join(app_dir, "circle_detector_configs.json")
            
            # 检查文件是否存在
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    self.param_configs = json.load(f)
        except Exception as e:
            messagebox.showerror("错误", f"加载配置文件时出错: {str(e)}")
            self.param_configs = {}  # 重置为空字典

    def toggle_user_circle(self):
        """切换用户画圆功能的开启/关闭状态"""
        if self.user_circle_enabled.get():
            # 开启画圆功能，绑定鼠标事件
            self.orig_canvas.bind("<ButtonPress-1>", self.start_drawing_circle)
            self.orig_canvas.bind("<B1-Motion>", self.drawing_circle)
            self.orig_canvas.bind("<ButtonRelease-1>", self.end_drawing_circle)
            self.status_bar.config(text="已启用自定义检测范围功能，请在原始图像上画圆")
        else:
            # 关闭画圆功能，解绑鼠标事件
            self.orig_canvas.unbind("<ButtonPress-1>")
            self.orig_canvas.unbind("<B1-Motion>")
            self.orig_canvas.unbind("<ButtonRelease-1>")
            # 清除用户画的圆
            self.clear_user_circle()
            self.status_bar.config(text="已关闭自定义检测范围功能")
    
    def update_radius_offset(self):
        """更新用户画圆的半径偏移量"""
        self.user_circle_radius_offset = self.radius_offset_var.get()
        # 如果已经有用户画的圆，更新最小半径和最大半径
        if self.user_circle is not None and self.user_circle_enabled.get():
            self.update_radius_from_user_circle()
    
    def clear_user_circle(self):
        """清除用户画的圆"""
        self.user_circle = None
        # 如果原始图像已加载，重新显示原始图像
        if self.original_img is not None:
            self.display_image(cv2.cvtColor(self.original_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像")
    
    def start_drawing_circle(self, event):
        """开始画圆"""
        if self.original_img is None:
            return
        
        # 获取画布大小和原始图像大小
        canvas_width = self.orig_canvas.winfo_width()
        canvas_height = self.orig_canvas.winfo_height()
        img_height, img_width = self.original_img.shape[:2]
        
        # 计算缩放比例
        if canvas_width / canvas_height > img_width / img_height:
            scale = canvas_height / img_height
            new_height = canvas_height
            new_width = int(img_width * scale)
        else:
            scale = canvas_width / img_width
            new_width = canvas_width
            new_height = int(img_height * scale)
        
        # 计算图像在画布上的实际尺寸
        display_width = new_width
        display_height = new_height
        
        # 计算图像的左上角坐标
        offset_x = max(0, (canvas_width - display_width) // 2)
        offset_y = max(0, (canvas_height - display_height) // 2)
        
        # 将画布坐标转换为图像坐标
        if event.x < offset_x or event.x > offset_x + display_width or \
           event.y < offset_y or event.y > offset_y + display_height:
            return  # 点击位置在图像外
            
        img_x = int((event.x - offset_x) / scale)
        img_y = int((event.y - offset_y) / scale)
        
        self.is_drawing = True
        self.drawing_start = (img_x, img_y)
        # 清除之前画的圆
        self.clear_user_circle()
    
    def drawing_circle(self, event):
        """画圆过程中"""
        if not self.is_drawing or self.original_img is None or self.drawing_start is None:
            return
            
        # 获取画布大小和原始图像大小
        canvas_width = self.orig_canvas.winfo_width()
        canvas_height = self.orig_canvas.winfo_height()
        img_height, img_width = self.original_img.shape[:2]
        
        # 计算缩放比例
        if canvas_width / canvas_height > img_width / img_height:
            scale = canvas_height / img_height
            new_height = canvas_height
            new_width = int(img_width * scale)
        else:
            scale = canvas_width / img_width
            new_width = canvas_width
            new_height = int(img_height * scale)
        
        # 计算图像在画布上的实际尺寸
        display_width = new_width
        display_height = new_height
        
        # 计算图像的左上角坐标
        offset_x = max(0, (canvas_width - display_width) // 2)
        offset_y = max(0, (canvas_height - display_height) // 2)
        
        # 将画布坐标转换为图像坐标
        if event.x < offset_x or event.x > offset_x + display_width or \
           event.y < offset_y or event.y > offset_y + display_height:
            return  # 鼠标位置在图像外
            
        img_x = int((event.x - offset_x) / scale)
        img_y = int((event.y - offset_y) / scale)
        
        # 计算半径
        start_x, start_y = self.drawing_start
        radius = int(((img_x - start_x) ** 2 + (img_y - start_y) ** 2) ** 0.5)
        
        # 绘制临时圆
        temp_img = self.original_img.copy()
        cv2.circle(temp_img, (start_x, start_y), radius, (0, 255, 0), 2)
        cv2.circle(temp_img, (start_x, start_y), 2, (0, 0, 255), -1)
        # 绘制最小半径圆
        min_radius = max(1, radius - self.user_circle_radius_offset)
        cv2.circle(temp_img, (start_x, start_y), min_radius, (0, 0, 255), 1)
        # 绘制最大半径圆
        max_radius = radius + self.user_circle_radius_offset
        cv2.circle(temp_img, (start_x, start_y), max_radius, (255, 0, 0), 1)
        
        # 显示半径信息
        cv2.putText(temp_img, f"r = {radius}", (start_x + radius + 10, start_y), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        cv2.putText(temp_img, f"min_r = {min_radius}", (start_x - 150, start_y - radius - 10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(temp_img, f"max_r = {max_radius}", (start_x - 150, start_y + radius + 20), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
        
        # 更新显示
        self.display_image(cv2.cvtColor(temp_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像 (绘制圆)")
    
    def end_drawing_circle(self, event):
        """完成画圆"""
        if not self.is_drawing or self.original_img is None or self.drawing_start is None:
            return
            
        # 获取画布大小和原始图像大小
        canvas_width = self.orig_canvas.winfo_width()
        canvas_height = self.orig_canvas.winfo_height()
        img_height, img_width = self.original_img.shape[:2]
        
        # 计算缩放比例
        if canvas_width / canvas_height > img_width / img_height:
            scale = canvas_height / img_height
            new_height = canvas_height
            new_width = int(img_width * scale)
        else:
            scale = canvas_width / img_width
            new_width = canvas_width
            new_height = int(img_height * scale)
        
        # 计算图像在画布上的实际尺寸
        display_width = new_width
        display_height = new_height
        
        # 计算图像的左上角坐标
        offset_x = max(0, (canvas_width - display_width) // 2)
        offset_y = max(0, (canvas_height - display_height) // 2)
        
        # 将画布坐标转换为图像坐标
        if event.x < offset_x or event.x > offset_x + display_width or \
           event.y < offset_y or event.y > offset_y + display_height:
            return  # 鼠标位置在图像外
            
        img_x = int((event.x - offset_x) / scale)
        img_y = int((event.y - offset_y) / scale)
        
        # 计算半径
        start_x, start_y = self.drawing_start
        radius = int(((img_x - start_x) ** 2 + (img_y - start_y) ** 2) ** 0.5)
        
        # 保存用户画的圆
        self.user_circle = (start_x, start_y, radius)
        
        # 更新最小半径和最大半径
        self.update_radius_from_user_circle()
        
        # 绘制最终的圆
        final_img = self.original_img.copy()
        cv2.circle(final_img, (start_x, start_y), radius, (0, 255, 0), 2)
        cv2.circle(final_img, (start_x, start_y), 2, (0, 0, 255), -1)
        # 绘制最小半径圆
        min_radius = max(1, radius - self.user_circle_radius_offset)
        cv2.circle(final_img, (start_x, start_y), min_radius, (0, 0, 255), 1)
        # 绘制最大半径圆
        max_radius = radius + self.user_circle_radius_offset
        cv2.circle(final_img, (start_x, start_y), max_radius, (255, 0, 0), 1)
        
        # 显示半径信息
        cv2.putText(final_img, f"r = {radius}", (start_x + radius + 10, start_y), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        cv2.putText(final_img, f"min_r = {min_radius}", (start_x - 150, start_y - radius - 10), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        cv2.putText(final_img, f"max_r = {max_radius}", (start_x - 150, start_y + radius + 20), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
        
        # 更新显示
        self.display_image(cv2.cvtColor(final_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像 (已设置检测半径)")
        
        # 重置绘图状态
        self.is_drawing = False
        self.status_bar.config(text=f"已设置检测半径范围: {min_radius} - {max_radius}像素")
    
    def update_radius_from_user_circle(self):
        """根据用户画的圆更新最小半径和最大半径"""
        if self.user_circle is None:
            return
            
        _, _, radius = self.user_circle
        min_radius = max(1, radius - self.user_circle_radius_offset)
        max_radius = radius + self.user_circle_radius_offset
        
        # 更新滑块值
        self.min_radius_var.set(min_radius)
        self.max_radius_var.set(max_radius)

    def validate_and_update_param(self, param_name):
        """验证并更新用户输入的参数值"""
        try:
            # 根据参数名称获取对应的控件变量和验证范围
            if param_name == "blur_kernel":
                value = self.blur_kernel_var.get()
                # 确保核大小为奇数且在有效范围内
                if value % 2 == 0:
                    value += 1  # 确保为奇数
                value = max(1, min(51, value))
                self.blur_kernel_var.set(value)
                # 更新预览
                self.update_blur_preview()
            
            elif param_name == "min_radius":
                value = self.min_radius_var.get()
                # 确保在有效范围内
                value = max(1, min(100, value))
                self.min_radius_var.set(value)
                # 更新预览
                self.update_radius_preview()
            
            elif param_name == "max_radius":
                value = self.max_radius_var.get()
                # 确保在有效范围内
                value = max(40, min(300, value))
                self.max_radius_var.set(value)
                # 更新预览
                self.update_radius_preview()
            
            elif param_name == "radius_offset":
                value = self.radius_offset_var.get()
                # 确保在有效范围内
                value = max(1, min(50, value))
                self.radius_offset_var.set(value)
                # 更新半径偏移量
                self.update_radius_offset()
            
            elif param_name == "param1":
                value = self.param1_var.get()
                # 确保在有效范围内
                value = max(10, min(200, value))
                self.param1_var.set(value)
                # 更新预览
                self.update_edge_preview()
            
            elif param_name == "param2":
                value = self.param2_var.get()
                # 确保在有效范围内
                value = max(10, min(80, value))
                self.param2_var.set(value)
            
            elif param_name == "brightness":
                value = self.brightness_var.get()
                # 确保在有效范围内
                value = max(0.1, min(5.0, value))
                self.brightness_var.set(value)
                # 更新预览
                self.update_brightness()
            
            elif param_name == "contrast":
                value = self.contrast_var.get()
                # 确保在有效范围内
                value = max(0.1, min(10.0, value))
                self.contrast_var.set(value)
                # 更新预览
                self.update_contrast()
            
            # 更新状态栏
            self.status_bar.config(text=f"已更新参数: {param_name} = {value}")
            
        except (ValueError, tk.TclError) as e:
            # 处理输入错误
            messagebox.showerror("输入错误", f"请输入有效的数值: {str(e)}")
            
            # 重置为当前值
            if param_name == "blur_kernel":
                self.blur_kernel_var.set(9 if self.blur_kernel_var.get() % 2 == 0 else self.blur_kernel_var.get())
            elif param_name == "min_radius":
                self.min_radius_var.set(10)
            elif param_name == "max_radius":
                self.max_radius_var.set(100)
            elif param_name == "radius_offset":
                self.radius_offset_var.set(self.user_circle_radius_offset)
            elif param_name == "param1":
                self.param1_var.set(100)
            elif param_name == "param2":
                self.param2_var.set(15)
            elif param_name == "brightness":
                self.brightness_var.set(1.0)
            elif param_name == "contrast":
                self.contrast_var.set(1.0)

    def on_window_configure(self, event):
        """处理窗口大小变化事件"""
        # 只响应主窗口的大小变化，忽略其他控件的大小变化
        if event.widget == self.root:
            # 如果有图像，则在窗口大小调整后重新显示
            if hasattr(self, 'original_img') and self.original_img is not None:
                # 获取当前选中的标签页
                current_tab = self.current_tab_index
                
                # 延迟100毫秒后重新显示图像，避免频繁刷新
                self.root.after(100, lambda: self.refresh_current_image(current_tab))

    def refresh_current_image(self, tab_index):
        """刷新当前显示的图像"""
        try:
            # 根据当前标签页显示相应的图像
            if tab_index == 0 and self.original_img is not None:  # 原始图像
                # 检查是否已绘制用户圆
                if self.user_circle_enabled.get() and self.user_circle is not None:
                    # 重新绘制带用户圆的图像
                    uc_x, uc_y, uc_r = self.user_circle
                    min_r = max(1, uc_r - self.user_circle_radius_offset)
                    max_r = uc_r + self.user_circle_radius_offset
                    
                    # 绘制最终的圆
                    final_img = self.original_img.copy()
                    cv2.circle(final_img, (uc_x, uc_y), uc_r, (0, 255, 0), 2)
                    cv2.circle(final_img, (uc_x, uc_y), 2, (0, 0, 255), -1)
                    cv2.circle(final_img, (uc_x, uc_y), min_r, (0, 0, 255), 1)
                    cv2.circle(final_img, (uc_x, uc_y), max_r, (255, 0, 0), 1)
                    
                    # 显示半径信息
                    cv2.putText(final_img, f"r = {uc_r}", (uc_x + uc_r + 10, uc_y), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    cv2.putText(final_img, f"min_r = {min_r}", (uc_x - 150, uc_y - uc_r - 10), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                    cv2.putText(final_img, f"max_r = {max_r}", (uc_x - 150, uc_y + uc_r + 20), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                    
                    self.display_image(cv2.cvtColor(final_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像 (已设置检测半径)")
                else:
                    # 显示调整亮度对比度后的原始图像
                    adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
                    self.display_image(cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像")
                    
            elif tab_index == 1 and self.blurred_img is not None:  # 高斯模糊
                self.display_image(self.blurred_img, self.blur_canvas, "高斯模糊")
                
            elif tab_index == 2 and self.edges_img is not None:  # 边缘检测
                self.display_image(self.edges_img, self.edge_canvas, "边缘检测")
                
            elif tab_index == 3 and self.result_img is not None:  # 检测结果
                self.display_image(cv2.cvtColor(self.result_img, cv2.COLOR_BGR2RGB), self.result_canvas, "检测结果")
        except Exception as e:
            print(f"刷新图像出错: {str(e)}")

    def apply_all_parameters(self):
        """验证并应用所有参数"""
        try:
            # 从字符串变量中获取值
            # 更新视场宽度
            try:
                new_width = float(self.field_width_str.get())
                if new_width <= 0:
                    messagebox.showerror("错误", "视场宽度必须为正数")
                    # 恢复输入框显示为当前有效值
                    self.field_width_str.set(str(self.field_width))
                else:
                    self.field_width = new_width
                    self.field_width_var.set(new_width)
            except ValueError:
                messagebox.showerror("错误", "视场宽度必须为有效数字")
                self.field_width_str.set(str(self.field_width))
                
            # 更新高斯模糊核大小
            try:
                blur_kernel = int(self.blur_kernel_str.get())
                # 确保核大小为奇数且在有效范围内
                if blur_kernel % 2 == 0:
                    blur_kernel += 1  # 确保为奇数
                blur_kernel = max(1, min(51, blur_kernel))
                self.blur_kernel_var.set(blur_kernel)
                self.blur_kernel_str.set(str(blur_kernel))
            except ValueError:
                messagebox.showerror("错误", "高斯模糊核大小必须为整数")
                self.blur_kernel_str.set(str(self.blur_kernel_var.get()))
            
            # 更新最小半径
            try:
                min_radius = int(self.min_radius_str.get())
                min_radius = max(1, min(100, min_radius))
                self.min_radius_var.set(min_radius)
                self.min_radius_str.set(str(min_radius))
            except ValueError:
                messagebox.showerror("错误", "最小半径必须为整数")
                self.min_radius_str.set(str(self.min_radius_var.get()))
            
            # 更新最大半径
            try:
                max_radius = int(self.max_radius_str.get())
                max_radius = max(40, min(300, max_radius))
                self.max_radius_var.set(max_radius)
                self.max_radius_str.set(str(max_radius))
            except ValueError:
                messagebox.showerror("错误", "最大半径必须为整数")
                self.max_radius_str.set(str(self.max_radius_var.get()))
            
            # 更新半径偏移量
            try:
                radius_offset = int(self.radius_offset_str.get())
                radius_offset = max(1, min(50, radius_offset))
                self.radius_offset_var.set(radius_offset)
                self.radius_offset_str.set(str(radius_offset))
                self.user_circle_radius_offset = radius_offset
            except ValueError:
                messagebox.showerror("错误", "半径偏移量必须为整数")
                self.radius_offset_str.set(str(self.radius_offset_var.get()))
            
            # 更新边缘检测参数
            try:
                param1 = int(self.param1_str.get())
                param1 = max(10, min(200, param1))
                self.param1_var.set(param1)
                self.param1_str.set(str(param1))
            except ValueError:
                messagebox.showerror("错误", "边缘检测参数必须为整数")
                self.param1_str.set(str(self.param1_var.get()))
            
            # 更新累加器阈值
            try:
                param2 = int(self.param2_str.get())
                param2 = max(10, min(80, param2))
                self.param2_var.set(param2)
                self.param2_str.set(str(param2))
            except ValueError:
                messagebox.showerror("错误", "累加器阈值必须为整数")
                self.param2_str.set(str(self.param2_var.get()))
            
            # 更新亮度增益
            try:
                brightness = float(self.brightness_str.get())
                brightness = max(0.1, min(5.0, brightness))
                self.brightness_var.set(brightness)
                self.brightness_str.set(str(brightness))
            except ValueError:
                messagebox.showerror("错误", "亮度增益必须为浮点数")
                self.brightness_str.set(str(self.brightness_var.get()))
            
            # 更新对比度
            try:
                contrast = float(self.contrast_str.get())
                contrast = max(0.1, min(10.0, contrast))
                self.contrast_var.set(contrast)
                self.contrast_str.set(str(contrast))
            except ValueError:
                messagebox.showerror("错误", "对比度必须为浮点数")
                self.contrast_str.set(str(self.contrast_var.get()))
            
            # 如果有图像，更新预览
            if self.original_img is not None:
                # 应用亮度和对比度调整
                adjusted_img = self.adjust_brightness_contrast(self.original_img.copy())
                
                # 显示原始图像
                self.display_image(cv2.cvtColor(adjusted_img, cv2.COLOR_BGR2RGB), self.orig_canvas, "原始图像")
                
                # 更新高斯模糊预览
                self.update_blur_preview(switch_tab=False)
                
                # 更新边缘检测预览
                self.update_edge_preview(switch_tab=False)
                
                # 更新半径预览
                self.update_radius_preview()
                
                # 如果已经有用户画的圆，更新半径显示
                if self.user_circle is not None and self.user_circle_enabled.get():
                    self.update_radius_from_user_circle()
            
            # 更新状态
            self.status_bar.config(text="已应用所有参数更改")
            
        except Exception as e:
            # 处理未预期的错误
            messagebox.showerror("输入错误", f"应用参数时出错: {str(e)}")

    def on_fit_canvas_click(self, event):
        if self.original_img is None:
            return
        canvas_width = self.fit_canvas.winfo_width()
        canvas_height = self.fit_canvas.winfo_height()
        img_height, img_width = self.original_img.shape[:2]
        if canvas_width / canvas_height > img_width / img_height:
            scale = canvas_height / img_height
            new_height = canvas_height
            new_width = int(img_width * scale)
        else:
            scale = canvas_width / img_width
            new_width = canvas_width
            new_height = int(img_height * scale)
        offset_x = max(0, (canvas_width - new_width) // 2)
        offset_y = max(0, (canvas_height - new_height) // 2)
        img_x = int((event.x - offset_x) / scale)
        img_y = int((event.y - offset_y) / scale)
        if img_x < 0 or img_x >= img_width or img_y < 0 or img_y >= img_height:
            return
        self.fit_points.append((img_x, img_y))
        self.update_fit_canvas()

    def update_fit_canvas(self):
        self.fit_canvas.delete("all")
        if self.original_img is not None:
            canvas_width = self.fit_canvas.winfo_width()
            canvas_height = self.fit_canvas.winfo_height()
            img = self.original_img.copy()
            h, w = img.shape[:2]
            aspect_ratio = w / h
            if canvas_width / canvas_height > aspect_ratio:
                new_height = canvas_height
                new_width = int(new_height * aspect_ratio)
            else:
                new_width = canvas_width
                new_height = int(new_width / aspect_ratio)
            resized_img = cv2.resize(img, (new_width, new_height), interpolation=cv2.INTER_AREA)
            pil_img = Image.fromarray(cv2.cvtColor(resized_img, cv2.COLOR_BGR2RGB))
            photo = ImageTk.PhotoImage(pil_img)
            self.fit_canvas.image = photo
            x_pos = max(0, (canvas_width - new_width) // 2)
            y_pos = max(0, (canvas_height - new_height) // 2)
            self.fit_canvas.create_image(x_pos, y_pos, anchor=tk.NW, image=photo)
            for px, py in self.fit_points:
                cx = int(px * new_width / w) + x_pos
                cy = int(py * new_height / h) + y_pos
                self.fit_canvas.create_oval(cx-3, cy-3, cx+3, cy+3, fill="red")
            if len(self.fit_points) >= 3:
                xc, yc, r = self.least_squares_circle(self.fit_points)
                self.fit_circle = (xc, yc, r)
                cx = int(xc * new_width / w) + x_pos
                cy = int(yc * new_height / h) + y_pos
                rr = int(r * new_width / w)
                self.fit_canvas.create_oval(cx-rr, cy-rr, cx+rr, cy+rr, outline="blue", width=2)
                pixel_to_micron = self.field_width / w
                xc_um = round(xc * pixel_to_micron, 2)
                yc_um = round(yc * pixel_to_micron, 2)
                r_um = round(r * pixel_to_micron, 2)
                self.fit_param_label.config(text=f"圆心: ({xc:.2f}, {yc:.2f}) 像素, 半径: {r:.2f} 像素 | 圆心: ({xc_um:.2f}, {yc_um:.2f}) 微米, 半径: {r_um:.2f} 微米")
            else:
                self.fit_circle = None
                self.fit_param_label.config(text="请在图像上点击选取3个及以上点进行拟合")

    def least_squares_circle(self, points):
        import numpy as np
        pts = np.array(points)
        x = pts[:,0]
        y = pts[:,1]
        A = np.c_[2*x, 2*y, np.ones(len(points))]
        b = x**2 + y**2
        sol, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
        xc, yc, c = sol
        r = np.sqrt(c + xc**2 + yc**2)
        return xc, yc, r

    def save_fit_result(self):
        if self.original_img is None or self.fit_circle is None:
            messagebox.showinfo("提示", "请先选点并拟合圆")
            return
        import tkinter.filedialog as fd
        file_path = fd.asksaveasfilename(title="保存拟合结果图像", defaultextension=".jpg",
            filetypes=[("JPEG 图像", "*.jpg;*.jpeg"), ("PNG 图像", "*.png"), ("所有文件", "*.*")])
        if not file_path:
            return
        img = self.original_img.copy()
        xc, yc, r = self.fit_circle
        cv2.circle(img, (int(xc), int(yc)), int(r), (255,0,0), 2)
        for px, py in self.fit_points:
            cv2.circle(img, (int(px), int(py)), 3, (0,0,255), -1)
        cv2.imwrite(file_path, img)
        param_path = file_path.rsplit('.',1)[0] + '_circle.txt'
        pixel_to_micron = self.field_width / img.shape[1]
        xc_um = round(xc * pixel_to_micron, 2)
        yc_um = round(yc * pixel_to_micron, 2)
        r_um = round(r * pixel_to_micron, 2)
        with open(param_path, 'w', encoding='utf-8') as f:
            f.write(f"圆心像素: ({xc:.2f}, {yc:.2f})\\n半径像素: {r:.2f}\\n")
            f.write(f"圆心微米: ({xc_um:.2f}, {yc_um:.2f})\\n半径微米: {r_um:.2f}\\n")
            f.write(f"选点: {self.fit_points}\\n")
        messagebox.showinfo("成功", f"已保存拟合结果图像和参数到:\\n{file_path}\\n{param_path}")

    def reset_fit_points(self):
        """重置多点拟合圆所有点并刷新视场参数"""
        self.fit_points = []
        self.fit_circle = None
        # 刷新视场参数显示
        self.fit_param_label.config(text="请在图像上点击选取3个及以上点进行拟合")
        self.update_fit_canvas()
        # 可选：弹窗提示
        # messagebox.showinfo("提示", "已重置所有选点")

    def undo_fit_point(self):
        """撤回上一步选点"""
        if self.fit_points:
            self.fit_points.pop()
            self.update_fit_canvas()


# 删除命令行接口，改为简单启动GUI
def main():
    """启动GUI界面"""
    root = tk.Tk()
    root.title("圆形检测工具 v1.8.6")  # 更新窗口标题，显示版本号
    app = CircleDetectorApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()