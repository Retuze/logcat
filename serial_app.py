import tkinter as tk
from tkinter import ttk, scrolledtext
import serial
import serial.tools.list_ports
from threading import Thread, Event
import queue
import datetime
from collections import deque
import random
import time
import re

class SerialDisplayApp:
    def __init__(self, root):
        self.root = root
        self.root.title("串口数据显示")
        self.root.geometry("800x600")
        
        # 串口配置
        self.serial_conn = None
        self.stop_event = Event()
        self.data_queue = queue.Queue()
        
        # 数据存储（使用deque进行高效的数据管理）
        self.data_buffer = deque(maxlen=10000)  # 最多保存10000条记录
        self.display_start_index = 0  # 当前显示的起始索引
        self.display_lines = 20  # 每次显示的行数
        
        # 过滤相关
        self.filtered_data = []  # 过滤后的数据
        self.predefined_levels = ["TRACE", "DEBUG", "INFO", "WARN", "ERROR", "FATAL"]  # 预定义日志级别
        self.custom_tags = {}  # 自定义标签及其选中状态 {tag_name: BooleanVar}
        self.selected_levels = set()  # 选中的日志级别
        
        # 测试数据相关
        self.mock_thread = None
        self.mock_stop_event = Event()
        
        # 创建界面
        self.setup_ui()
        
        # 定时处理数据队列
        self.root.after(100, self.process_queue)
    
    def setup_ui(self):
        # 主框架
        main_frame = ttk.Frame(self.root)
        main_frame.pack(expand=True, fill=tk.BOTH, padx=5, pady=5)
        
        # 串口连接面板
        conn_frame = ttk.LabelFrame(main_frame, text="串口设置", padding=10)
        conn_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 端口选择
        ttk.Label(conn_frame, text="端口:").grid(row=0, column=0, padx=5)
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(conn_frame, textvariable=self.port_var)
        self.port_combo.grid(row=0, column=1, padx=5)
        
        # 波特率
        ttk.Label(conn_frame, text="波特率:").grid(row=0, column=2, padx=5)
        self.baud_var = tk.StringVar(value="1500000")
        baud_combo = ttk.Combobox(conn_frame, textvariable=self.baud_var, 
                                 values=["9600", "19200", "38400", "57600", "115200","1500000"])
        baud_combo.grid(row=0, column=3, padx=5)
        
        # 连接按钮
        self.connect_btn = ttk.Button(conn_frame, text="连接", command=self.toggle_connection)
        self.connect_btn.grid(row=0, column=4, padx=5)
        
        # 刷新端口按钮
        refresh_btn = ttk.Button(conn_frame, text="刷新端口", command=self.refresh_ports)
        refresh_btn.grid(row=0, column=5, padx=5)
        
        # 控制面板
        control_frame = ttk.Frame(main_frame)
        control_frame.pack(fill=tk.X, pady=(0, 5))
        
        # 时间戳选项
        self.timestamp_var = tk.BooleanVar(value=False)
        timestamp_check = ttk.Checkbutton(
            control_frame,
            text="显示时间戳",
            variable=self.timestamp_var,
            command=self.on_timestamp_toggle
        )
        timestamp_check.pack(side=tk.LEFT, padx=5)
        
        # 自动滚动选项
        self.autoscroll_var = tk.BooleanVar(value=True)
        autoscroll_check = ttk.Checkbutton(
            control_frame,
            text="自动滚动",
            variable=self.autoscroll_var
        )
        autoscroll_check.pack(side=tk.LEFT, padx=5)
        
        # 测试数据按钮
        test_frame = ttk.Frame(control_frame)
        test_frame.pack(side=tk.LEFT, padx=20)
        
        add_test_btn = ttk.Button(
            test_frame,
            text="添加测试数据",
            command=self.add_test_data
        )
        add_test_btn.pack(side=tk.LEFT, padx=2)
        
        self.mock_btn = ttk.Button(
            test_frame,
            text="启动模拟数据流",
            command=self.toggle_mock_data
        )
        self.mock_btn.pack(side=tk.LEFT, padx=2)
        
        # 过滤控制面板
        filter_frame = ttk.LabelFrame(main_frame, text="过滤设置", padding=5)
        filter_frame.pack(fill=tk.X, pady=(5, 0))
        
        # 第一行：Level过滤和关键字
        filter_row1 = ttk.Frame(filter_frame)
        filter_row1.pack(fill=tk.X, pady=(0, 5))
        
        # Level过滤 - 使用复选框
        level_frame = ttk.LabelFrame(filter_row1, text="日志级别", padding=3)
        level_frame.pack(side=tk.LEFT, padx=5)
        
        # 创建级别复选框
        self.level_vars = {}
        level_checkframe = ttk.Frame(level_frame)
        level_checkframe.pack()
        
        for i, level in enumerate(self.predefined_levels):
            var = tk.BooleanVar(value=True)  # 默认全选
            self.level_vars[level] = var
            self.selected_levels.add(level)
            
            check = ttk.Checkbutton(
                level_checkframe,
                text=level,
                variable=var,
                command=self.on_level_change
            )
            check.grid(row=i//3, column=i%3, sticky='w', padx=2)
        
        # 关键字过滤
        keyword_frame = ttk.LabelFrame(filter_row1, text="关键字", padding=3)
        keyword_frame.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        
        self.keyword_var = tk.StringVar()
        self.keyword_entry = ttk.Entry(
            keyword_frame,
            textvariable=self.keyword_var,
            width=20
        )
        self.keyword_entry.pack(fill=tk.X)
        self.keyword_var.trace('w', self.on_keyword_change)
        
        # 操作按钮
        button_frame = ttk.Frame(filter_row1)
        button_frame.pack(side=tk.RIGHT, padx=5)
        
        clear_filter_btn = ttk.Button(
            button_frame,
            text="清除过滤",
            command=self.clear_filters
        )
        clear_filter_btn.pack()
        
        # 第二行：标签过滤
        filter_row2 = ttk.Frame(filter_frame)
        filter_row2.pack(fill=tk.X)
        
        tag_frame = ttk.LabelFrame(filter_row2, text="标签过滤", padding=3)
        tag_frame.pack(fill=tk.X, padx=5)
        
        # 添加标签输入区域
        add_tag_frame = ttk.Frame(tag_frame)
        add_tag_frame.pack(fill=tk.X, pady=(0, 5))
        
        ttk.Label(add_tag_frame, text="添加标签:").pack(side=tk.LEFT)
        self.new_tag_var = tk.StringVar()
        self.new_tag_entry = ttk.Entry(
            add_tag_frame,
            textvariable=self.new_tag_var,
            width=15
        )
        self.new_tag_entry.pack(side=tk.LEFT, padx=(5, 2))
        self.new_tag_entry.bind('<Return>', self.add_custom_tag)
        
        add_tag_btn = ttk.Button(
            add_tag_frame,
            text="添加",
            command=self.add_custom_tag,
            width=6
        )
        add_tag_btn.pack(side=tk.LEFT, padx=2)
        
        # 自动提取标签按钮
        auto_extract_btn = ttk.Button(
            add_tag_frame,
            text="自动提取",
            command=self.auto_extract_tags,
            width=8
        )
        auto_extract_btn.pack(side=tk.LEFT, padx=2)
        
        # 全选/全不选按钮
        select_all_btn = ttk.Button(
            add_tag_frame,
            text="全选",
            command=self.select_all_tags,
            width=6
        )
        select_all_btn.pack(side=tk.LEFT, padx=2)
        
        select_none_btn = ttk.Button(
            add_tag_frame,
            text="全不选",
            command=self.select_no_tags,
            width=6
        )
        select_none_btn.pack(side=tk.LEFT, padx=2)
        
        # 标签显示区域 - 支持自动换行
        self.tag_display_frame = ttk.Frame(tag_frame)
        self.tag_display_frame.pack(fill=tk.X, pady=(5, 0))
        
        # 标签容器 - 用于存放所有标签控件
        self.tag_container = ttk.Frame(self.tag_display_frame)
        self.tag_container.pack(fill=tk.X)
        
        # 绑定容器大小改变事件，用于重新布局标签
        self.tag_container.bind("<Configure>", self.on_tag_container_resize)
        
        # 当前行和行容器列表
        self.current_row = None
        self.row_frames = []
        self.tag_widgets = []  # 存储所有标签控件
        
        # 清空按钮
        clear_btn = ttk.Button(
            control_frame,
            text="清空显示",
            command=self.clear_display
        )
        clear_btn.pack(side=tk.RIGHT, padx=5)
        
        # 数据显示区域
        display_frame = ttk.Frame(main_frame)
        display_frame.pack(expand=True, fill=tk.BOTH)
        
        # 创建带滚动条的Text widget用于虚拟化显示
        text_frame = ttk.Frame(display_frame)
        text_frame.pack(expand=True, fill=tk.BOTH)
        
        # 垂直滚动条
        self.v_scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL)
        self.v_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 水平滚动条
        self.h_scrollbar = ttk.Scrollbar(text_frame, orient=tk.HORIZONTAL)
        self.h_scrollbar.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Text widget用于显示数据
        self.data_text = tk.Text(
            text_frame,
            font=('Courier New', 10),
            yscrollcommand=self.update_v_scrollbar,
            xscrollcommand=self.h_scrollbar.set,
            wrap=tk.NONE,
            state=tk.DISABLED
        )
        self.data_text.pack(expand=True, fill=tk.BOTH)
        
        # 配置滚动条
        self.v_scrollbar.config(command=self.on_scrollbar_move)
        self.h_scrollbar.config(command=self.data_text.xview)
        
        # 绑定事件
        self.data_text.bind("<MouseWheel>", self.on_mousewheel)
        self.data_text.bind("<Configure>", self.on_text_configure)
        
        # 虚拟化相关变量
        self.total_lines = 0
        self.visible_start = 0
        self.visible_end = 0
        self.line_height = 1.0  # 字符行高
        self.page_size = 50  # 每页显示的行数
        
        # 状态栏
        self.status_var = tk.StringVar(value="准备就绪")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var)
        status_bar.pack(fill=tk.X)
        
        # 初始刷新端口
        self.refresh_ports()
        
        # 初始化滚动条状态和过滤器
        self.root.after_idle(self.init_filters)
    
    def refresh_ports(self):
        ports = [port.device for port in serial.tools.list_ports.comports()]
        self.port_combo['values'] = ports
        if ports:
            self.port_combo.current(0)
    
    def toggle_connection(self):
        if self.serial_conn and self.serial_conn.is_open:
            # 断开连接
            self.stop_event.set()
            self.serial_conn.close()
            self.connect_btn.config(text="连接")
            self.status_var.set("已断开连接")
        else:
            # 连接串口
            port = self.port_var.get()
            if not port:
                self.status_var.set("错误: 请选择端口")
                return
            
            try:
                baudrate = int(self.baud_var.get())
            except ValueError:
                self.status_var.set("错误: 无效的波特率")
                return
            
            try:
                self.serial_conn = serial.Serial(port, baudrate, timeout=1)
                self.stop_event.clear()
                self.read_thread = Thread(target=self.read_serial, daemon=True)
                self.read_thread.start()
                self.connect_btn.config(text="断开")
                self.status_var.set(f"已连接 {port} @ {baudrate} bps")
            except serial.SerialException as e:
                self.status_var.set(f"连接错误: {str(e)}")
    
    def read_serial(self):
        buffer = ""
        while not self.stop_event.is_set():
            try:
                data = self.serial_conn.readline().decode('utf-8', errors='replace')
                if data:
                    buffer += data
                    if '\n' in buffer:
                        lines = buffer.split('\n')
                        timestamp = datetime.datetime.now()
                        for line in lines[:-1]:
                            if line.strip():  # 只处理非空行
                                # 将时间戳和数据一起放入队列
                                self.data_queue.put({
                                    'timestamp': timestamp,
                                    'data': line.strip()
                                })
                        buffer = lines[-1]
            except serial.SerialException:
                break
        
        self.serial_conn.close()
    
    def clear_display(self):
        """清空显示区域"""
        self.data_buffer.clear()
        self.filtered_data.clear()
        self.total_lines = 0
        self.visible_start = 0
        self.visible_end = 0
        self.data_text.config(state=tk.NORMAL)
        self.data_text.delete(1.0, tk.END)
        self.data_text.config(state=tk.DISABLED)
        self.update_v_scrollbar()
        
        # 清除标签控件
        for widget in self.tag_widgets:
            widget.destroy()
        self.tag_widgets.clear()
        for row_frame in self.row_frames:
            row_frame.destroy()
        self.row_frames.clear()
        self.custom_tags.clear()

    def process_queue(self):
        """处理数据队列并显示"""
        new_data_added = False
        
        # 处理队列中的所有数据
        while not self.data_queue.empty():
            try:
                item = self.data_queue.get_nowait()
                self.data_buffer.append(item)
                new_data_added = True
            except queue.Empty:
                break
        
        # 如果有新数据，应用过滤并显示
        if new_data_added:
            # 新数据添加时不重置滚动位置
            self.apply_filters(reset_scroll=False)
            if self.autoscroll_var.get():
                self.scroll_to_bottom()
            else:
                self.update_display()
        
        self.root.after(100, self.process_queue)
    
    def parse_log_line(self, data):
        """解析日志行，提取level和标签"""
        level = None
        tag = None
        
        # 匹配开头的标签，如 [INFO], [ERROR] 等
        level_pattern = r'^\[([A-Z]+)\]'
        level_match = re.match(level_pattern, data)
        if level_match:
            level = level_match.group(1)
        
        # 匹配level后面的标签，如 NetworkManager, AuthService 等
        # 假设格式为 [LEVEL] Tag: message 或 [LEVEL] Tag message
        tag_pattern = r'^\[[A-Z]+\]\s*([^:\s]+)'
        tag_match = re.match(tag_pattern, data)
        if tag_match:
            tag = tag_match.group(1)
        
        return level, tag
    
    def add_custom_tag(self, event=None):
        """添加自定义标签"""
        tag_name = self.new_tag_var.get().strip()
        if not tag_name:
            return
        
        # 检查标签是否已存在
        if tag_name in self.custom_tags:
            self.new_tag_var.set("")
            return
        
        # 创建新标签变量
        tag_var = tk.BooleanVar(value=True)
        self.custom_tags[tag_name] = tag_var
        
        # 清空输入框
        self.new_tag_var.set("")
        
        # 取消可能存在的延迟布局
        if hasattr(self, '_resize_timer'):
            self.root.after_cancel(self._resize_timer)
        
        # 重新布局标签
        self.arrange_tags()
        
        # 应用过滤（过滤条件改变，重置滚动位置）
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def auto_extract_tags(self):
        """自动从现有数据中提取标签"""
        extracted_tags = set()
        
        # 从所有数据中提取标签
        for item in self.data_buffer:
            level, tag = self.parse_log_line(item['data'])
            if tag and tag not in self.custom_tags:
                extracted_tags.add(tag)
        
        # 批量添加提取到的标签
        added_count = 0
        for tag in sorted(extracted_tags):
            if tag not in self.custom_tags:
                tag_var = tk.BooleanVar(value=False)  # 默认不选中
                self.custom_tags[tag] = tag_var
                added_count += 1
        
        # 更新状态
        if added_count > 0:
            # 取消可能存在的延迟布局
            if hasattr(self, '_resize_timer'):
                self.root.after_cancel(self._resize_timer)
            
            # 一次性重新布局所有标签
            self.arrange_tags()
            # 应用过滤（新增标签，重置滚动位置）
            self.apply_filters(reset_scroll=True)
            self.update_display()
    
    def select_all_tags(self):
        """选中所有标签"""
        for var in self.custom_tags.values():
            var.set(True)
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def select_no_tags(self):
        """取消选中所有标签"""
        for var in self.custom_tags.values():
            var.set(False)
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def create_tag_widget(self, tag_name, tag_var):
        """创建标签UI控件"""
        # 这个方法现在已经不被使用，标签创建统一在 arrange_tags 中处理
        pass
    
    def remove_tag(self, tag_name, widget_frame):
        """删除标签"""
        if tag_name in self.custom_tags:
            del self.custom_tags[tag_name]
        
        # 取消可能存在的延迟布局
        if hasattr(self, '_resize_timer'):
            self.root.after_cancel(self._resize_timer)
        
        # 重新布局剩余标签
        self.arrange_tags()
        
        # 应用过滤（过滤条件改变，重置滚动位置）
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def arrange_tags(self):
        """自动排列标签，支持换行"""
        # 清除现有的行布局
        for row_frame in self.row_frames:
            row_frame.destroy()
        self.row_frames.clear()
        
        if not self.custom_tags:
            # 清空控件列表
            self.tag_widgets.clear()
            return
        
        # 清除现有的标签控件
        for widget in self.tag_widgets:
            try:
                widget.destroy()
            except tk.TclError:
                # 控件已经被销毁，忽略错误
                pass
        self.tag_widgets.clear()
        
        # 更新容器布局以获取准确的宽度
        self.tag_container.update_idletasks()
        container_width = self.tag_container.winfo_width()
        
        # 如果容器宽度还没有确定，使用一个默认值
        if container_width <= 1:
            container_width = 600  # 默认宽度
        
        # 当前行和行宽度
        current_row_frame = None
        current_row_width = 0
        tag_spacing = 5  # 标签之间的间距
        row_spacing = 2   # 行之间的间距
        
        # 重新创建所有标签控件
        for tag_name, tag_var in self.custom_tags.items():
            # 估算标签宽度：复选框文本长度 + 删除按钮 + 间距
            tag_width = len(tag_name) * 8 + 50  # 估算宽度
            
            # 检查是否需要新行
            if (current_row_frame is None or 
                current_row_width + tag_width + tag_spacing > container_width - 20):  # 留出边距
                
                # 创建新行
                current_row_frame = ttk.Frame(self.tag_container)
                current_row_frame.pack(fill=tk.X, pady=row_spacing)
                self.row_frames.append(current_row_frame)
                current_row_width = 0
            
            # 在当前行创建标签控件
            self.create_tag_in_row(tag_name, tag_var, current_row_frame)
            
            # 更新行宽度
            current_row_width += tag_width + tag_spacing
    
    def create_tag_in_row(self, tag_name, tag_var, row_frame):
        """在指定行中创建标签控件"""
        # 创建标签控件容器
        tag_widget_frame = ttk.Frame(row_frame)
        tag_widget_frame.pack(side=tk.LEFT, padx=5, pady=2)
        
        # 复选框
        check = ttk.Checkbutton(
            tag_widget_frame,
            text=tag_name,
            variable=tag_var,
            command=self.on_tag_change
        )
        check.pack(side=tk.LEFT)
        
        # 删除按钮
        delete_btn = ttk.Button(
            tag_widget_frame,
            text="×",
            width=3,
            command=lambda: self.remove_tag(tag_name, tag_widget_frame)
        )
        delete_btn.pack(side=tk.LEFT, padx=(2, 0))
        
        # 存储标签控件信息
        self.tag_widgets.append(tag_widget_frame)
    
    def on_tag_container_resize(self, event):
        """标签容器大小改变时重新布局"""
        # 避免频繁调用，使用延迟执行
        if hasattr(self, '_resize_timer'):
            self.root.after_cancel(self._resize_timer)
        self._resize_timer = self.root.after(200, self.arrange_tags)
    
    def on_level_change(self):
        """日志级别选择改变"""
        # 更新选中的级别集合
        self.selected_levels.clear()
        for level, var in self.level_vars.items():
            if var.get():
                self.selected_levels.add(level)
        
        # 应用过滤（过滤条件改变，重置滚动位置）
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def on_tag_change(self):
        """标签选择改变"""
        # 应用过滤（过滤条件改变，重置滚动位置）
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def apply_filters(self, reset_scroll=True):
        """应用过滤器"""
        # 记住当前滚动位置
        old_visible_start = self.visible_start if hasattr(self, 'visible_start') else 0
        
        self.filtered_data = []
        
        keyword = self.keyword_var.get().lower()
        selected_tags = {tag for tag, var in self.custom_tags.items() if var.get()}
        
        for item in self.data_buffer:
            data = item['data']
            level, tag = self.parse_log_line(data)
            
            # Level过滤 - 如果没有选中任何级别，则显示所有
            if self.selected_levels and level and level not in self.selected_levels:
                continue
            
            # 标签过滤 - 如果有选中的标签，则只显示匹配的标签
            if selected_tags:
                if not tag or tag not in selected_tags:
                    continue
            
            # 关键字过滤
            if keyword and keyword not in data.lower():
                continue
            
            self.filtered_data.append(item)
        
        # 更新总行数
        old_total_lines = self.total_lines if hasattr(self, 'total_lines') else 0
        self.total_lines = len(self.filtered_data)
        
        # 根据参数决定是否重置滚动位置
        if reset_scroll:
            self.visible_start = 0
            self.visible_end = 0
        else:
            # 保持滚动位置，但需要确保不超出新的数据范围
            if self.total_lines > 0:
                visible_lines = self.get_visible_lines()
                max_start = max(0, self.total_lines - visible_lines)
                self.visible_start = min(old_visible_start, max_start)
            else:
                self.visible_start = 0
            self.visible_end = 0
    
    def on_keyword_change(self, *args):
        """关键字输入改变时的回调"""
        # 延迟过滤以减少频繁更新
        if hasattr(self, '_keyword_timer'):
            self.root.after_cancel(self._keyword_timer)
        self._keyword_timer = self.root.after(300, self._delayed_keyword_filter)
    
    def _delayed_keyword_filter(self):
        """延迟的关键字过滤"""
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def clear_filters(self):
        """清除所有过滤器"""
        # 清除日志级别选择 - 全选
        for var in self.level_vars.values():
            var.set(True)
        self.selected_levels = set(self.predefined_levels)
        
        # 清除标签选择 - 全部取消选中（但不删除标签）
        for var in self.custom_tags.values():
            var.set(False)
        
        # 清除关键字
        self.keyword_var.set("")
        
        # 应用过滤（过滤条件改变，重置滚动位置）
        self.apply_filters(reset_scroll=True)
        self.update_display()
    
    def init_filters(self):
        """初始化过滤器状态"""
        self.apply_filters(reset_scroll=True)
        self.update_v_scrollbar()
        self.update_display()
    
    def format_line(self, item):
        """格式化显示行，根据设置决定是否显示时间戳"""
        if self.timestamp_var.get():
            timestamp_str = item['timestamp'].strftime("%H:%M:%S.%f")[:-3]  # 精确到毫秒
            return f"[{timestamp_str}] {item['data']}"
        else:
            return item['data']
    
    def get_visible_lines(self):
        """获取当前可见的行数"""
        try:
            widget_height = self.data_text.winfo_height()
            if widget_height <= 1:
                return self.page_size
            # 估算每行高度（字体大小 + 行间距）
            estimated_line_height = 16  # 10pt字体大约16像素高
            visible_lines = max(widget_height // estimated_line_height - 1, 10)
            return min(visible_lines, self.page_size)
        except:
            return self.page_size
    
    def update_display(self):
        """更新显示区域（虚拟化显示）"""
        if len(self.filtered_data) == 0:
            # 清空显示区域
            self.data_text.config(state=tk.NORMAL)
            self.data_text.delete(1.0, tk.END)
            self.data_text.config(state=tk.DISABLED)
            self.update_v_scrollbar()
            
            # 更新状态栏
            total_count = len(self.data_buffer)
            if total_count > 0:
                self.status_var.set(f"过滤后: 0 / {total_count} 条记录")
            else:
                self.status_var.set("准备就绪")
            return
        
        # 获取当前可见区域
        visible_lines = self.get_visible_lines()
        
        # 确保可见范围在有效范围内
        max_start = max(0, self.total_lines - visible_lines)
        self.visible_start = max(0, min(self.visible_start, max_start))
        self.visible_end = min(self.visible_start + visible_lines, self.total_lines)
        
        # 更新Text widget内容
        self.data_text.config(state=tk.NORMAL)
        self.data_text.delete(1.0, tk.END)
        
        # 只显示可见范围内的内容（使用过滤后的数据）
        lines_to_show = []
        for i in range(self.visible_start, self.visible_end):
            if i < len(self.filtered_data):
                line = self.format_line(self.filtered_data[i])
                lines_to_show.append(line)
        
        if lines_to_show:
            content = '\n'.join(lines_to_show)
            self.data_text.insert(1.0, content)
        
        self.data_text.config(state=tk.DISABLED)
        
        # 更新滚动条
        self.update_v_scrollbar()
        
        # 更新状态栏显示滚动信息
        if self.total_lines > 0:
            visible_lines = self.get_visible_lines()
            total_count = len(self.data_buffer)
            filtered_count = len(self.filtered_data)
            
            # 显示过滤信息
            filter_info = ""
            
            # 显示级别过滤信息
            if len(self.selected_levels) < len(self.predefined_levels):
                if self.selected_levels:
                    levels_str = ",".join(sorted(self.selected_levels))
                    filter_info += f"Level:{levels_str} "
                else:
                    filter_info += "Level:无 "
            
            # 显示标签过滤信息
            selected_tags = [tag for tag, var in self.custom_tags.items() if var.get()]
            if selected_tags:
                tags_str = ",".join(selected_tags[:3])  # 最多显示3个标签
                if len(selected_tags) > 3:
                    tags_str += f"等{len(selected_tags)}个"
                filter_info += f"Tag:{tags_str} "
            
            # 显示关键字过滤信息
            if self.keyword_var.get():
                filter_info += f"关键字:'{self.keyword_var.get()}' "
            
            status_text = f"显示: {self.visible_start+1}-{min(self.visible_end, self.total_lines)} / {filtered_count}"
            if filtered_count != total_count:
                status_text += f" (总计: {total_count})"
            if filter_info:
                status_text += f" [{filter_info.strip()}]"
            
            self.status_var.set(status_text)
    
    def scroll_to_bottom(self):
        """滚动到底部"""
        if self.total_lines > 0:
            visible_lines = self.get_visible_lines()
            self.visible_start = max(0, self.total_lines - visible_lines)
            self.update_display()
    
    def update_v_scrollbar(self, *args):
        """更新垂直滚动条显示"""
        if not hasattr(self, 'v_scrollbar'):
            return
        
        if self.total_lines == 0:
            # 没有数据时，滚动条显示为满格
            self.v_scrollbar.set(0.0, 1.0)
            return
        
        visible_lines = self.get_visible_lines()
        if self.total_lines <= visible_lines:
            # 所有数据都可见，滚动条满格  
            self.v_scrollbar.set(0.0, 1.0)
        else:
            # 计算滚动条的相对位置和大小
            # top: 滚动条顶部位置 (0.0 到 1.0)
            # bottom: 滚动条底部位置 (0.0 到 1.0)
            top = self.visible_start / self.total_lines
            visible_ratio = visible_lines / self.total_lines
            bottom = min(top + visible_ratio, 1.0)
            
            # 确保top和bottom在有效范围内
            top = max(0.0, min(top, 1.0))
            bottom = max(top, min(bottom, 1.0))
            
            self.v_scrollbar.set(top, bottom)
    
    def on_scrollbar_move(self, *args):
        """滚动条移动事件处理"""
        if self.total_lines == 0:
            return
        
        visible_lines = self.get_visible_lines()
        max_start = max(0, self.total_lines - visible_lines)
        
        if args[0] == "moveto":
            # 滚动到指定位置 (拖拽滚动条)
            position = float(args[1])
            # position 是滚动条顶部的相对位置 (0.0 到 1.0)
            self.visible_start = int(position * self.total_lines)
            # 确保不超出最大可滚动范围
            self.visible_start = min(self.visible_start, max_start)
            
        elif args[0] == "scroll":
            # 滚动指定步数 (点击滚动条箭头或空白区域)
            step = int(args[1])
            direction = args[2]
            if direction == "units":
                # 按行滚动 (点击箭头)
                self.visible_start += step * 3  # 每次滚动3行
            elif direction == "pages":
                # 按页滚动 (点击空白区域)
                self.visible_start += step * visible_lines
        
        # 确保范围有效
        self.visible_start = max(0, min(self.visible_start, max_start))
        
        # 更新显示，但不要触发滚动条更新以避免循环
        self.update_display()
    
    def on_mousewheel(self, event):
        """处理鼠标滚轮事件"""
        if self.total_lines == 0:
            return "break"
        
        # 鼠标滚轮向上滚动为负值，向下为正值
        # 向上滚动显示较早的数据（减小索引）
        direction = -1 if event.delta > 0 else 1
        
        # 每次滚动3行
        scroll_amount = 3 * direction
        self.visible_start += scroll_amount
        
        # 确保索引在有效范围内
        visible_lines = self.get_visible_lines()
        max_start = max(0, self.total_lines - visible_lines)
        self.visible_start = max(0, min(self.visible_start, max_start))
        
        self.update_display()
        return "break"  # 阻止默认的滚动行为
    
    def on_text_configure(self, event):
        """Text widget大小改变时的回调"""
        # 窗口大小改变时，重新计算显示
        if self.total_lines > 0:
            self.update_display()
    
    def on_timestamp_toggle(self):
        """时间戳显示开关切换时的回调函数"""
        # 时间戳切换时重新显示，不需要重新过滤
        self.update_display()
    
    def add_test_data(self):
        """添加一批测试数据"""
        test_messages = [
            "System startup completed",
            "Sensor data: temperature=25.6°C, humidity=60%", 
            "GPS coordinates: 39.9042,116.4074",
            "Battery level: 85%",
            "Network connection established",
            "Data packet received: size=1024 bytes",
            "Error: Connection timeout",
            "Retry attempt 1/3",
            "Connection restored",
            "Processing data stream...",
            "Memory usage: 45% (2.3GB/5.0GB)",
            "CPU load: 67%",
            "Disk I/O: Read 45MB/s, Write 23MB/s",
            "Warning: High temperature detected",
            "Fan speed increased to 3200 RPM",
            "System performance normal",
            "Backup process started",
            "Files backed up: 1,247 items",
            "Backup completed successfully",
            "System ready for operation"
        ]
        
        # 随机添加10-20条测试数据
        num_messages = random.randint(10, 20)
        current_time = datetime.datetime.now()
        
        for i in range(num_messages):
            # 每条消息间隔几毫秒到几秒
            time_offset = datetime.timedelta(milliseconds=random.randint(100, 5000))
            message_time = current_time + time_offset * i
            
            message = random.choice(test_messages)
            # 随机添加一些数值变化
            if "temperature" in message:
                temp = random.uniform(20.0, 35.0)
                humidity = random.randint(40, 80)
                message = f"Sensor data: temperature={temp:.1f}°C, humidity={humidity}%"
            elif "Battery level" in message:
                battery = random.randint(20, 100)
                message = f"Battery level: {battery}%"
            elif "CPU load" in message:
                cpu = random.randint(20, 95)
                message = f"CPU load: {cpu}%"
            
            self.data_queue.put({
                'timestamp': message_time,
                'data': message
            })
        
        # 状态信息会在update_display中更新，这里不需要设置
    
    def toggle_mock_data(self):
        """切换模拟数据流"""
        if self.mock_thread and self.mock_thread.is_alive():
            # 停止模拟数据流
            self.mock_stop_event.set()
            self.mock_btn.config(text="启动模拟数据流")
            self.status_var.set("模拟数据流已停止")
        else:
            # 启动模拟数据流
            self.mock_stop_event.clear()
            self.mock_thread = Thread(target=self.generate_mock_data, daemon=True)
            self.mock_thread.start()
            self.mock_btn.config(text="停止模拟数据流")
            self.status_var.set("模拟数据流已启动")
    
    def generate_mock_data(self):
        """生成模拟数据流"""
        log_types = [
            "INFO", "DEBUG", "WARNING", "ERROR", "TRACE"
        ]
        
        components = [
            "NetworkManager", "DatabaseEngine", "AuthService", 
            "FileSystem", "CacheManager", "MessageQueue",
            "Scheduler", "Renderer", "Parser", "Validator"
        ]
        
        actions = [
            "processing request", "updating cache", "validating data",
            "establishing connection", "parsing response", "executing query",
            "rendering view", "scheduling task", "cleanup operation",
            "initializing component", "shutting down", "restarting service"
        ]
        
        counter = 0
        while not self.mock_stop_event.is_set():
            try:
                # 随机生成日志消息
                log_type = random.choice(log_types)
                component = random.choice(components)
                action = random.choice(actions)
                
                # 随机添加一些额外信息
                extra_info = ""
                if random.random() < 0.3:  # 30%概率添加额外信息
                    if log_type == "ERROR":
                        extra_info = f" - Error code: {random.randint(1000, 9999)}"
                    elif log_type == "WARNING":
                        extra_info = f" - Retry count: {random.randint(1, 5)}"
                    else:
                        extra_info = f" - Duration: {random.randint(10, 500)}ms"
                
                counter += 1
                message = f"[{log_type}] {component}: {action}{extra_info} (#{counter})"
                
                self.data_queue.put({
                    'timestamp': datetime.datetime.now(),
                    'data': message
                })
                
                # 随机间隔时间 (100ms - 2s)
                sleep_time = random.uniform(0.1, 2.0)
                self.mock_stop_event.wait(sleep_time)
                
            except Exception as e:
                print(f"Mock data generation error: {e}")
                break

if __name__ == "__main__":
    root = tk.Tk()
    app = SerialDisplayApp(root)
    root.mainloop()