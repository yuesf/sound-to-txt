"""
GUI界面模块 - Tkinter双栏显示
"""
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk
import tkinter.font as tkfont
import threading
import logging
from config import GUI_CONFIG

logger = logging.getLogger(__name__)


class TranslatorGUI:
    """实时翻译GUI界面"""
    
    def __init__(self, root):
        self.root = root
        self.config = GUI_CONFIG
        
        # 回调函数（由主程序设置）
        self.on_start_callback = None
        self.on_stop_callback = None
        self.on_clear_callback = None
        
        self.base_width = int(self.config["window_size"].split("x")[0])
        self.title_font = tkfont.Font(
            family=self.config["font_family"],
            size=self.config["font_size_title"],
            weight="bold",
        )
        self.body_font = tkfont.Font(
            family=self.config["font_family"],
            size=self.config["font_size_content"],
        )
        
        self._setup_window()
        self._create_widgets()
        self.root.bind("<Configure>", self._on_window_resize)
        
    def _setup_window(self):
        """设置窗口属性"""
        # 获取屏幕尺寸
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        # 计算窗口尺寸和位置
        window_width = int(screen_width * 0.85)  # 屏幕宽度的85%
        window_height = 320  # 初始高度
        x_position = (screen_width - window_width) // 2  # 水平居中
        y_position = screen_height - window_height - 60  # 位于任务栏上方（假设任务栏高度约为60px）
        
        self.root.title(self.config["title"])
        self.root.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
        self.root.configure(bg=self.config["bg_color"])
        self.root.minsize(window_width, 150)
        self.root.maxsize(window_width, 600)  # 最大高度限制
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        
        # 设置窗口为顶层窗口（浮层）
        self.root.attributes('-topmost', True)
        # 保留窗口边框和标题栏，以便用户可以移动窗口和访问功能按钮
    
    def _create_widgets(self):
        """创建GUI组件"""
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "TFrame",
            background=self.config["bg_color"],
        )
        style.configure(
            "Control.TFrame",
            background=self.config["bg_color"],
        )
        style.configure(
            "Accent.TButton",
            font=(self.config["font_family"], 11, "bold"),
            padding=(12, 8),
        )
        style.map(
            "Accent.TButton",
            foreground=[("disabled", "#ccc")],
            background=[("active", "#1d4ed8")],
        )
        style.configure(
            "Danger.TButton",
            font=(self.config["font_family"], 11, "bold"),
            padding=(12, 8),
        )
        style.map("Danger.TButton", foreground=[("disabled", "#ccc")])
        
        container = ttk.Frame(self.root, padding=(15, 10), style="TFrame")
        container.grid(column=0, row=0, sticky="nsew")
        container.columnconfigure(0, weight=1)
        container.rowconfigure(2, weight=1)
        
        # ===== 顶部控制栏 =====
        control_frame = ttk.Frame(container, style="Control.TFrame")
        control_frame.grid(column=0, row=0, sticky="ew", pady=(0, 10))
        control_frame.columnconfigure(3, weight=1)
        
        self.start_btn = ttk.Button(
            control_frame,
            text="▶ 开始捕获",
            command=self._on_start_click,
            style="Accent.TButton",
        )
        self.start_btn.grid(column=0, row=0, padx=(0, 10))
        
        self.stop_btn = ttk.Button(
            control_frame,
            text="⏸ 停止捕获",
            command=self._on_stop_click,
            style="Danger.TButton",
            state=tk.DISABLED,
        )
        self.stop_btn.grid(column=1, row=0, padx=(0, 10))
        
        clear_btn = ttk.Button(
            control_frame,
            text="🗑 清空",
            command=self._on_clear_click,
        )
        clear_btn.grid(column=2, row=0, padx=(0, 10))
        
        self.status_label = ttk.Label(
            control_frame,
            text="● 就绪",
            foreground="#6b7280",
            font=(self.config["font_family"], 11),
            background=self.config["bg_color"],
        )
        self.status_label.grid(column=3, row=0, sticky="e")
        
        # ===== 标题栏（用于移动窗口） =====
        title_frame = ttk.Frame(container, style="Control.TFrame")
        title_frame.grid(column=0, row=1, sticky="ew", pady=(0, 5))
        title_frame.columnconfigure(0, weight=1)
        
        title_label = ttk.Label(
            title_frame,
            text=self.config["title"],
            font=(self.config["font_family"], 10, "bold"),
            background=self.config["bg_color"],
            foreground="#333"
        )
        title_label.grid(column=0, row=0, sticky="w")
        
        # 绑定鼠标事件以支持拖动窗口
        title_frame.bind("<ButtonPress-1>", self._start_move)
        title_frame.bind("<ButtonRelease-1>", self._stop_move)
        title_frame.bind("<B1-Motion>", self._on_move)
        title_label.bind("<ButtonPress-1>", self._start_move)
        title_label.bind("<ButtonRelease-1>", self._stop_move)
        title_label.bind("<B1-Motion>", self._on_move)
        
        # ===== 文本显示区域（单栏中英对照） =====
        frame = ttk.Frame(container, padding=(10, 5), style="TFrame")
        frame.grid(column=0, row=2, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        
        self.english_text = scrolledtext.ScrolledText(
            frame,
            wrap=tk.WORD,
            font=self.body_font,
            bg=self.config["text_bg_color"],
            fg="#1f2937",
            relief=tk.FLAT,
            padx=12,
            pady=12,
            highlightthickness=1,
            highlightcolor="#e5e7eb",
            highlightbackground="#e5e7eb",
            height=3  # 默认显示三行
        )
        self.english_text.grid(column=0, row=1, sticky="nsew")
        
        # 设置英文文本样式：英文用蓝色，中文用绿色
        self.english_text.tag_config("english", foreground="#2563eb", font=(self.config["font_family"], self.config["font_size_content"], "normal"))
        self.english_text.tag_config("chinese", foreground="#22c55e", font=(self.config["font_family"], self.config["font_size_content"], "normal"))
        
        # 保留chinese_text引用以兼容旧代码
        self.chinese_text = self.english_text
        self._offset_x = 0
        self._offset_y = 0
    
    def _start_move(self, event):
        """开始移动窗口"""
        self._offset_x = event.x
        self._offset_y = event.y
    
    def _stop_move(self, event):
        """停止移动窗口"""
        self._offset_x = None
        self._offset_y = None
    
    def _on_move(self, event):
        """移动窗口"""
        x = self.root.winfo_x() + event.x - self._offset_x
        y = self.root.winfo_y() + event.y - self._offset_y
        self.root.geometry(f"+{x}+{y}")
    
    def _on_start_click(self):
        """启动按钮点击事件"""
        if self.on_start_callback:
            try:
                self.on_start_callback()
                self.start_btn.config(state=tk.DISABLED)
                self.stop_btn.config(state=tk.NORMAL)
                self.update_status("● 正在运行", "#4CAF50")
            except Exception as e:
                messagebox.showerror("错误", f"启动失败: {str(e)}")
    
    def _on_stop_click(self):
        """停止按钮点击事件"""
        if self.on_stop_callback:
            self.on_stop_callback()
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            self.update_status("● 已停止", "#f44336")
    
    def _on_clear_click(self):
        """清空按钮点击事件"""
        self.clear_text()
        if self.on_clear_callback:
            self.on_clear_callback()
    
    def update_pair(self, english_text, chinese_text):
        """更新中英对照显示（一句英文，一句中文，逐句换行）"""
        def _update():
            if not english_text.strip() and not chinese_text.strip():
                return
            # 在同一个文本区域显示中英对照
            # 格式：英文（蓝色）\n中文（绿色）\n\n（空行分隔每对）
            start_pos = self.english_text.index(tk.END)
            if english_text.strip():
                self.english_text.insert(tk.END, english_text + "\n", "english")
            if chinese_text.strip():
                self.english_text.insert(tk.END, chinese_text + "\n", "chinese")
            self.english_text.insert(tk.END, "\n")
            self.english_text.see(tk.END)
            self._trim_text(self.english_text)
        
        self.root.after(0, _update)
    
    def update_english(self, text):
        """更新英文显示区域（兼容旧接口）"""
        self.update_pair(text, "")
    
    def update_chinese(self, text):
        """更新中文显示区域（兼容旧接口，已废弃）"""
        pass
    
    def update_status(self, text, color="#666"):
        """更新状态标签"""
        def _update():
            self.status_label.config(text=text, foreground=color)
        
        self.root.after(0, _update)
    
    def clear_text(self):
        """清空所有文本"""
        self.english_text.delete(1.0, tk.END)
        self.chinese_text.delete(1.0, tk.END)
    
    def _trim_text(self, text_widget):
        """限制文本框最大字符数"""
        max_chars = self.config["max_display_chars"]
        content = text_widget.get(1.0, tk.END)
        if len(content) > max_chars:
            text_widget.delete(1.0, f"1.{len(content) - max_chars}")
    
    def set_callbacks(self, on_start, on_stop, on_clear):
        """设置回调函数"""
        self.on_start_callback = on_start
        self.on_stop_callback = on_stop
        self.on_clear_callback = on_clear
    
    def run(self):
        """启动GUI主循环"""
        self.root.mainloop()
    
    def _on_window_resize(self, event):
        """根据窗口大小动态调整字体"""
        if event.widget is not self.root:
            return
        width = max(event.width, self.base_width * 0.6)
        ratio = width / self.base_width
        title_size = max(11, min(int(self.config["font_size_title"] * ratio), 18))
        body_size = max(10, min(int(self.config["font_size_content"] * ratio), 18))
        if self.title_font["size"] != title_size:
            self.title_font.configure(size=title_size)
        if self.body_font["size"] != body_size:
            self.body_font.configure(size=body_size)

# 测试代码
if __name__ == "__main__":
    import time
    
    root = tk.Tk()
    gui = TranslatorGUI(root)
    
    def test_start():
        print("启动测试")
        # 模拟数据更新
        for i in range(3):
            gui.update_english(f"Test English text {i+1}")
            gui.update_chinese(f"测试中文文本 {i+1}")
            time.sleep(0.5)
    
    def test_stop():
        print("停止测试")
    
    def test_clear():
        print("清空测试")
    
    gui.set_callbacks(test_start, test_stop, test_clear)
    gui.run()
