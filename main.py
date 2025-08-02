import tkinter as tk
from tkinter import ttk, scrolledtext
import random
import time
from datetime import datetime
from threading import Thread, Event
import queue

class LogGenerator:
    def __init__(self, log_queue):
        self.log_queue = log_queue
        self.stop_event = Event()
        self.tags = ['ActivityManager', 'WindowManager', 'PackageManager', 'SystemServer',
                    'AndroidRuntime', 'MyApp', 'Network', 'GPS', 'Bluetooth', 'Audio']
        self.levels = ['V', 'D', 'I', 'W', 'E']
        self.messages = [
            "Starting activity", "Binding service", "Received broadcast", 
            "Low memory warning", "Network disconnected", "GPS signal lost",
            "File not found", "Null pointer exception", "Database opened",
            "User logged in", "Cache cleared", "Permission denied",
            "Connection timeout", "Server response 200", "Data saved",
            "Invalid input", "Resource loaded", "Animation started",
            "Sensor data updated", "Bluetooth device connected"
        ]
        self.pids = ['1234', '5678', '9012', '3456', '7890']

    def generate_log(self):
        while not self.stop_event.is_set():
            time.sleep(random.uniform(0.1, 0.5))
            log_time = datetime.now().strftime("%m-%d %H:%M:%S.%f")[:-3]
            pid = random.choice(self.pids)
            level = random.choice(self.levels)
            tag = random.choice(self.tags)
            message = random.choice(self.messages)
            log_entry = {
                'time': log_time,
                'pid': pid,
                'level': level,
                'tag': tag,
                'message': message,
                'full_text': f"{log_time} {pid:>5} {pid:>5} {level} {tag:15}: {message}"
            }
            self.log_queue.put(log_entry)

    def stop(self):
        self.stop_event.set()

class LogcatApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Python Logcat (Tkinter)")
        self.root.geometry("800x600")
        
        self.log_queue = queue.Queue()
        self.log_generator = LogGenerator(self.log_queue)
        self.all_logs = []
        self.filtered_logs = []
        self.log_count = 0
        
        self.setup_ui()
        self.start_log_generator()
        self.root.after(100, self.process_log_queue)
        
    def setup_ui(self):
        # 控制面板框架
        control_frame = ttk.Frame(self.root, padding="5")
        control_frame.pack(fill=tk.X)
        
        # 日志级别过滤
        ttk.Label(control_frame, text="Level:").grid(row=0, column=0, padx=5)
        self.level_var = tk.StringVar(value="All")
        level_combo = ttk.Combobox(control_frame, textvariable=self.level_var, 
                                  values=["Verbose", "Debug", "Info", "Warning", "Error", "All"])
        level_combo.grid(row=0, column=1, padx=5)
        level_combo.bind("<<ComboboxSelected>>", self.filter_logs)
        
        # 标签过滤
        ttk.Label(control_frame, text="Tag:").grid(row=0, column=2, padx=5)
        self.tag_var = tk.StringVar(value="All")
        tag_combo = ttk.Combobox(control_frame, textvariable=self.tag_var,
                               values=["All", "ActivityManager", "WindowManager", "PackageManager", 
                                      "SystemServer", "AndroidRuntime", "MyApp", "Network", 
                                      "GPS", "Bluetooth", "Audio"])
        tag_combo.grid(row=0, column=3, padx=5)
        tag_combo.bind("<<ComboboxSelected>>", self.filter_logs)
        
        # 关键词过滤
        ttk.Label(control_frame, text="Keyword:").grid(row=0, column=4, padx=5)
        self.keyword_var = tk.StringVar()
        keyword_entry = ttk.Entry(control_frame, textvariable=self.keyword_var)
        keyword_entry.grid(row=0, column=5, padx=5)
        keyword_entry.bind("<KeyRelease>", self.filter_logs)
        
        # 自动滚动复选框
        self.auto_scroll_var = tk.BooleanVar(value=True)
        auto_scroll_check = ttk.Checkbutton(control_frame, text="Auto Scroll", 
                                          variable=self.auto_scroll_var)
        auto_scroll_check.grid(row=0, column=6, padx=5)
        
        # 清除按钮
        clear_btn = ttk.Button(control_frame, text="Clear", command=self.clear_logs)
        clear_btn.grid(row=0, column=7, padx=5)
        
        # 日志显示区域
        self.log_display = scrolledtext.ScrolledText(self.root, wrap=tk.NONE, font=('Courier New', 10))
        self.log_display.pack(expand=True, fill=tk.BOTH)
        
        # 状态栏
        self.status_frame = ttk.Frame(self.root)
        self.status_frame.pack(fill=tk.X)
        self.log_count_label = ttk.Label(self.status_frame, text="Logs: 0")
        self.log_count_label.pack(side=tk.RIGHT, padx=5)
        
    def start_log_generator(self):
        self.log_thread = Thread(target=self.log_generator.generate_log, daemon=True)
        self.log_thread.start()
        
    def process_log_queue(self):
        try:
            while True:
                log_entry = self.log_queue.get_nowait()
                self.all_logs.append(log_entry)
                self.log_count += 1
                self.log_count_label.config(text=f"Logs: {self.log_count}")
                
                if self.should_display(log_entry):
                    self.filtered_logs.append(log_entry)
                    self.display_log(log_entry)
        except queue.Empty:
            pass
        
        self.root.after(100, self.process_log_queue)
        
    def display_log(self, log_entry):
        # 设置不同日志级别的颜色
        color_map = {
            'V': 'gray',
            'D': 'blue',
            'I': 'green',
            'W': 'orange',
            'E': 'red'
        }
        
        self.log_display.configure(state='normal')
        self.log_display.insert(tk.END, log_entry['full_text'] + "\n", color_map.get(log_entry['level'], 'black'))
        self.log_display.configure(state='disabled')
        
        if self.auto_scroll_var.get():
            self.log_display.see(tk.END)
    
    def should_display(self, log_entry):
        # 检查日志级别
        level_filter = self.level_var.get()
        if level_filter != "All":
            level_map = {
                'Verbose': 'V', 'Debug': 'D', 'Info': 'I', 
                'Warning': 'W', 'Error': 'E'
            }
            if log_entry['level'] != level_map[level_filter]:
                return False
        
        # 检查标签
        tag_filter = self.tag_var.get()
        if tag_filter != "All" and log_entry['tag'] != tag_filter:
            return False
        
        # 检查关键词
        keyword = self.keyword_var.get().lower()
        if keyword and keyword not in log_entry['full_text'].lower():
            return False
            
        return True
    
    def filter_logs(self, event=None):
        self.log_display.configure(state='normal')
        self.log_display.delete(1.0, tk.END)
        self.log_display.configure(state='disabled')
        self.filtered_logs = []
        
        for log in self.all_logs:
            if self.should_display(log):
                self.filtered_logs.append(log)
                self.display_log(log)
    
    def clear_logs(self):
        self.log_display.configure(state='normal')
        self.log_display.delete(1.0, tk.END)
        self.log_display.configure(state='disabled')
        self.all_logs = []
        self.filtered_logs = []
        self.log_count = 0
        self.log_count_label.config(text="Logs: 0")
    
    def on_closing(self):
        self.log_generator.stop()
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = LogcatApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()