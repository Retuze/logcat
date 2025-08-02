import tkinter as tk
from tkinter import ttk, scrolledtext
import serial
import serial.tools.list_ports
from threading import Thread, Event
import queue

class SerialDisplayApp:
    def __init__(self, root):
        self.root = root
        self.root.title("串口数据显示")
        self.root.geometry("800x600")
        
        # 串口配置
        self.serial_conn = None
        self.stop_event = Event()
        self.data_queue = queue.Queue()
        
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
            variable=self.timestamp_var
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
        
        self.text_display = scrolledtext.ScrolledText(
            display_frame,
            wrap=tk.WORD,
            font=('Courier New', 10)
        )
        self.text_display.pack(expand=True, fill=tk.BOTH)
        
        # 状态栏
        self.status_var = tk.StringVar(value="准备就绪")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var)
        status_bar.pack(fill=tk.X)
        
        # 初始刷新端口
        self.refresh_ports()
    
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
                        for line in lines[:-1]:
                            self.data_queue.put(line.strip())
                        buffer = lines[-1]
            except serial.SerialException:
                break
        
        self.serial_conn.close()
    
    def clear_display(self):
        """清空显示区域"""
        self.text_display.configure(state='normal')
        self.text_display.delete(1.0, tk.END)
        self.text_display.configure(state='disabled')

    def process_queue(self):
        """处理数据队列并显示"""
        try:
            while True:
                line = self.data_queue.get_nowait()
                
                # 添加时间戳
                if self.timestamp_var.get():
                    from datetime import datetime
                    timestamp = datetime.now().strftime("[%H:%M:%S.%f")[:-3] + "] "
                    line = timestamp + line
                
                self.text_display.configure(state='normal')
                self.text_display.insert(tk.END, line + "\n")
                self.text_display.configure(state='disabled')
                
                if self.autoscroll_var.get():
                    self.text_display.see(tk.END)
        except queue.Empty:
            pass
        
        self.root.after(100, self.process_queue)

if __name__ == "__main__":
    root = tk.Tk()
    app = SerialDisplayApp(root)
    root.mainloop()