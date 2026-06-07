import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
import cv2
import numpy as np
import os
# 导入tkinterDnD2库
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    TKDND_AVAILABLE = True
except ImportError:
    TKDND_AVAILABLE = False

# 圆拟合窗口（复用你的最小二乘法拟合逻辑）
class CircleFitDialog(tk.Toplevel):
    def __init__(self, master, image_path, field_width=400):
        super().__init__(master)
        self.title("圆拟合")
        self.geometry("800x650")
        self.resizable(True, True)
        self.radius = None
        self.snapshot = None
        self.field_width = field_width
        self.fit_points = []
        self.fit_circle = None
        self.original_img = cv2.imread(image_path)
        if self.original_img is None:
            messagebox.showerror("错误", "无法读取图片")
            self.destroy()
            return
        self.img_path = image_path
        self.canvas = tk.Canvas(self, bg="white", height=480)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Button-1>", self.on_canvas_click)
        # 视场宽度输入
        param_frame = ttk.Frame(self)
        param_frame.pack(pady=5)
        ttk.Label(param_frame, text="视场宽度(微米):").pack(side=tk.LEFT)
        self.field_width_var = tk.DoubleVar(value=self.field_width)
        self.field_width_str = tk.StringVar(value=str(self.field_width))
        self.field_width_entry = ttk.Entry(param_frame, textvariable=self.field_width_str, width=8)
        self.field_width_entry.pack(side=tk.LEFT, padx=5)
        ttk.Button(param_frame, text="应用", command=self.update_field_width).pack(side=tk.LEFT, padx=5)
        self.param_label = ttk.Label(self, text="请在图像上点击3个及以上点进行拟合", font=("Arial", 11))
        self.param_label.pack(pady=5)
        btn_frame = ttk.Frame(self)
        btn_frame.pack(pady=5)
        ttk.Button(btn_frame, text="重置", command=self.reset_points).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="撤回", command=self.undo_point).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="保存", command=self.save_and_close).pack(side=tk.LEFT, padx=5)
        self.update_canvas()
        # 自动刷新，确保初次显示
        self.after(100, self.update_canvas)

    def update_field_width(self):
        try:
            new_width = float(self.field_width_str.get())
            if new_width <= 0:
                messagebox.showerror("错误", "视场宽度必须为正数")
                self.field_width_str.set(str(self.field_width))
                return
            self.field_width = new_width
            self.field_width_var.set(new_width)
            self.update_canvas()
        except ValueError:
            messagebox.showerror("错误", "请输入有效的数字")
            self.field_width_str.set(str(self.field_width))

    def on_canvas_click(self, event):
        if self.original_img is None:
            return
        canvas_width = self.canvas.winfo_width()
        canvas_height = self.canvas.winfo_height()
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
        self.update_canvas()

    def update_canvas(self):
        self.canvas.delete("all")
        if self.original_img is not None:
            canvas_width = self.canvas.winfo_width()
            canvas_height = self.canvas.winfo_height()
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
            self.canvas.image = photo
            x_pos = max(0, (canvas_width - new_width) // 2)
            y_pos = max(0, (canvas_height - new_height) // 2)
            self.canvas.create_image(x_pos, y_pos, anchor=tk.NW, image=photo)
            for px, py in self.fit_points:
                cx = int(px * new_width / w) + x_pos
                cy = int(py * new_height / h) + y_pos
                self.canvas.create_oval(cx-3, cy-3, cx+3, cy+3, fill="red")
            if len(self.fit_points) >= 3:
                xc, yc, r = self.least_squares_circle(self.fit_points)
                self.fit_circle = (xc, yc, r)
                cx = int(xc * new_width / w) + x_pos
                cy = int(yc * new_height / h) + y_pos
                rr = int(r * new_width / w)
                self.canvas.create_oval(cx-rr, cy-rr, cx+rr, cy+rr, outline="blue", width=2)
                pixel_to_micron = self.field_width / w
                r_um = round(r * pixel_to_micron, 2)
                self.param_label.config(text=f"半径: {r:.2f} 像素 | {r_um:.2f} 微米")
                self.radius = r_um
            else:
                self.fit_circle = None
                self.param_label.config(text="请在图像上点击3个及以上点进行拟合")
                self.radius = None
        # 修复初次进入时不显示图像：如果没有点也要显示原图
        elif self.original_img is not None and not self.fit_points:
            canvas_width = self.canvas.winfo_width()
            canvas_height = self.canvas.winfo_height()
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
            self.canvas.image = photo
            x_pos = max(0, (canvas_width - new_width) // 2)
            y_pos = max(0, (canvas_height - new_height) // 2)
            self.canvas.create_image(x_pos, y_pos, anchor=tk.NW, image=photo)

    def least_squares_circle(self, points):
        pts = np.array(points)
        x = pts[:,0]
        y = pts[:,1]
        A = np.c_[2*x, 2*y, np.ones(len(points))]
        b = x**2 + y**2
        sol, _, _, _ = np.linalg.lstsq(A, b, rcond=None)
        xc, yc, c = sol
        r = np.sqrt(c + xc**2 + yc**2)
        return xc, yc, r

    def reset_points(self):
        self.fit_points = []
        self.fit_circle = None
        self.update_canvas()

    def undo_point(self):
        if self.fit_points:
            self.fit_points.pop()
            self.update_canvas()

    def save_and_close(self):
        if self.radius is None:
            messagebox.showinfo("提示", "请先拟合圆并确保半径有效")
            return
        # 保存缩略图，尺寸由240像素增大到400像素
        img = self.original_img.copy()
        if self.fit_circle:
            xc, yc, r = self.fit_circle
            cv2.circle(img, (int(xc), int(yc)), int(r), (255,0,0), 2)
            for px, py in self.fit_points:
                cv2.circle(img, (int(px), int(py)), 3, (0,0,255), -1)
        h, w = img.shape[:2]
        scale = 200 / max(h, w)
        thumb = cv2.resize(img, (int(w*scale), int(h*scale)), interpolation=cv2.INTER_AREA)
        thumb_pil = Image.fromarray(cv2.cvtColor(thumb, cv2.COLOR_BGR2RGB))
        self.snapshot = ImageTk.PhotoImage(thumb_pil)
        self.destroy()

# 单个样本窗口
class SampleFrame(ttk.LabelFrame):
    def __init__(self, master, sample_id, remove_callback=None):
        super().__init__(master, text=f"样本 {sample_id}")
        self.sample_id = sample_id
        self.r1 = None
        self.r2 = None
        self.r1_pixel = None
        self.r2_pixel = None
        self.h1 = tk.DoubleVar()
        self.h2 = tk.DoubleVar()
        self.h = tk.StringVar(value="-")
        self.b = tk.StringVar(value="未计算")
        self.img1 = None
        self.img2 = None
        self.snapshot1 = None
        self.snapshot2 = None
        self.remove_callback = remove_callback
        self.field_width = tk.DoubleVar(value=400)
        self.radius1_um = tk.StringVar(value="-")
        self.radius2_um = tk.StringVar(value="-")

        # 删除按钮
        del_btn = ttk.Button(self, text="删除该样本", command=self.delete_self)
        del_btn.grid(row=0, column=3, padx=5, pady=5, sticky=tk.NE)

        # 视场宽度输入
        fw_frame = ttk.Frame(self)
        fw_frame.grid(row=0, column=2, padx=5, pady=5, sticky=tk.N)
        ttk.Label(fw_frame, text="视场宽度(um):").pack(side=tk.LEFT)
        self.fw_entry = ttk.Entry(fw_frame, textvariable=self.field_width, width=8)
        self.fw_entry.pack(side=tk.LEFT)
        ttk.Button(fw_frame, text="应用", command=self.update_radius_um).pack(side=tk.LEFT, padx=2)

        # 上表面
        up_frame = ttk.Frame(self)
        up_frame.grid(row=0, column=0, padx=5, pady=5)
        ttk.Label(up_frame, text="上表面:").pack()
        self.up_img_label = tk.Label(up_frame, text="拖拽或点击导入", bg="#e0e0e0", borderwidth=2, relief="groove")
        self.up_img_label.pack()
        self.up_img_label.bind("<Button-1>", lambda e: self.load_image(1))
        if TKDND_AVAILABLE:
            self.up_img_label.drop_target_register(DND_FILES)
            self.up_img_label.dnd_bind('<<Drop>>', lambda e: self.drop_image(e, 1))
        self.r1_label = ttk.Label(up_frame, textvariable=self.radius1_um, foreground="purple")
        self.r1_label.pack(pady=2)

        # 下表面
        down_frame = ttk.Frame(self)
        down_frame.grid(row=0, column=1, padx=5, pady=5)
        ttk.Label(down_frame, text="下表面:").pack()
        self.down_img_label = tk.Label(down_frame, text="拖拽或点击导入", bg="#e0e0e0", borderwidth=2, relief="groove")
        self.down_img_label.pack()
        self.down_img_label.bind("<Button-1>", lambda e: self.load_image(2))
        if TKDND_AVAILABLE:
            self.down_img_label.drop_target_register(DND_FILES)
            self.down_img_label.dnd_bind('<<Drop>>', lambda e: self.drop_image(e, 2))
        self.r2_label = ttk.Label(down_frame, textvariable=self.radius2_um, foreground="purple")
        self.r2_label.pack(pady=2)

        # 深度输入
        param_frame = ttk.Frame(self)
        param_frame.grid(row=1, column=0, columnspan=4, pady=5)
        ttk.Label(param_frame, text="h1(um):").pack(side=tk.LEFT)
        self.h1_entry = ttk.Entry(param_frame, textvariable=self.h1, width=8)
        self.h1_entry.pack(side=tk.LEFT, padx=2)
        ttk.Label(param_frame, text="h2(um):").pack(side=tk.LEFT)
        self.h2_entry = ttk.Entry(param_frame, textvariable=self.h2, width=8)
        self.h2_entry.pack(side=tk.LEFT, padx=2)
        ttk.Label(param_frame, text="h=h2-h1:").pack(side=tk.LEFT)
        self.h_label = ttk.Label(param_frame, textvariable=self.h, width=8, foreground="green")
        self.h_label.pack(side=tk.LEFT, padx=2)
        self.h1.trace_add('write', lambda *args: self.update_h())
        self.h2.trace_add('write', lambda *args: self.update_h())

        # 计算按钮
        self.calc_btn = ttk.Button(param_frame, text="计算深径比", command=self.calc_b)
        self.calc_btn.pack(side=tk.LEFT, padx=10)
        self.result_label = ttk.Label(param_frame, textvariable=self.b, foreground="blue")
        self.result_label.pack(side=tk.LEFT, padx=10)

    def update_radius_um(self):
        try:
            fw = float(self.field_width.get())
        except Exception:
            fw = 400
        # 重新换算r1, r2
        if self.r1_pixel is not None:
            r1_um = self.r1_pixel * fw / self.img1_width
            self.radius1_um.set(f"r1: {r1_um:.2f} um")
            self.r1 = r1_um
        else:
            self.radius1_um.set("r1: -")
            self.r1 = None
        if self.r2_pixel is not None:
            r2_um = self.r2_pixel * fw / self.img2_width
            self.radius2_um.set(f"r2: {r2_um:.2f} um")
            self.r2 = r2_um
        else:
            self.radius2_um.set("r2: -")
            self.r2 = None
        self.b.set("未计算")

    def update_h(self):
        try:
            h1_str = self.h1_entry.get()
            h2_str = self.h2_entry.get()
            if h1_str.strip() == "" or h2_str.strip() == "":
                self.h.set("-")
                return
            h1 = float(h1_str)
            h2 = float(h2_str)
            h_val = h2 - h1
            self.h.set(f"{h_val:.4f}")
        except Exception:
            self.h.set("-")

    def load_image(self, which):
        file_path = filedialog.askopenfilename(
            title="选择图片",
            filetypes=[("图像文件", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff"), ("所有文件", "*.")]
        )
        if not file_path:
            return
        self.open_fit_dialog(file_path, which)

    def drop_image(self, event, which):
        if not TKDND_AVAILABLE:
            return
        file_path = event.data.strip('{}')  # 去除大括号
        if os.path.isfile(file_path):
            self.open_fit_dialog(file_path, which)

    def open_fit_dialog(self, file_path, which):
        dlg = CircleFitDialog(self, file_path, field_width=float(self.field_width.get()))
        self.wait_window(dlg)
        if dlg.radius is not None and dlg.snapshot is not None:
            if which == 1:
                self.r1_pixel = dlg.fit_circle[2] if dlg.fit_circle else None
                self.img1_width = dlg.original_img.shape[1]
                self.snapshot1 = dlg.snapshot
                self.up_img_label.config(image=self.snapshot1, text="")
            else:
                self.r2_pixel = dlg.fit_circle[2] if dlg.fit_circle else None
                self.img2_width = dlg.original_img.shape[1]
                self.snapshot2 = dlg.snapshot
                self.down_img_label.config(image=self.snapshot2, text="")
            self.update_radius_um()
        self.b.set("未计算")

    def calc_b(self):
        try:
            h1_str = self.h1_entry.get()
            h2_str = self.h2_entry.get()
            if h1_str.strip() == "" or h2_str.strip() == "":
                self.b.set("请先输入深度并拟合两面孔径")
                return
            h1 = float(h1_str)
            h2 = float(h2_str)
            h = h2 - h1
            if self.r1 is None or self.r2 is None:
                self.b.set("请先输入深度并拟合两面孔径")
                return
            b = h / (self.r1 + self.r2)
            # 保留5位有效数字
            if b == 0:
                b_str = "0"
            elif abs(b) < 1e-4 or abs(b) > 1e5:
                b_str = f"B = {b:.5e}"
            else:
                b_str = f"B = {b:.5g}"
            self.b.set(b_str)
        except Exception:
            self.b.set("输入有误")

    def delete_self(self):
        if self.remove_callback:
            self.remove_callback(self)
        self.destroy()

# 主窗口
class DepthRatioApp:
    def __init__(self, root):
        self.root = root
        self.root.title("深径比计算器")
        self.root.geometry("900x600")
        self.samples = []
        self.sample_id = 1
        self.main_frame = ttk.Frame(root)
        self.main_frame.pack(fill=tk.BOTH, expand=True)
        # 滚动区域
        self.canvas = tk.Canvas(self.main_frame)
        self.scrollbar = ttk.Scrollbar(self.main_frame, orient=tk.VERTICAL, command=self.canvas.yview)
        self.samples_frame = ttk.Frame(self.canvas)
        self.samples_frame_id = self.canvas.create_window((0, 0), window=self.samples_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.samples_frame.bind("<Configure>", self.on_frame_configure)
        self.canvas.bind("<Configure>", self.on_canvas_configure)
        # 绑定鼠标滚轮
        self.canvas.bind_all("<MouseWheel>", self.on_mousewheel)  # Windows/Linux
        self.canvas.bind_all("<Button-4>", self.on_mousewheel)   # Mac/Linux上滚
        self.canvas.bind_all("<Button-5>", self.on_mousewheel)   # Mac/Linux下滚
        btn_frame = ttk.Frame(self.main_frame)
        btn_frame.pack(fill=tk.X, pady=10)
        ttk.Button(btn_frame, text="添加样本", command=self.add_sample).pack(side=tk.LEFT, padx=10)
        self.add_sample()

    def on_frame_configure(self, event):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def on_canvas_configure(self, event):
        self.canvas.itemconfig(self.samples_frame_id, width=event.width)

    def on_mousewheel(self, event):
        # Windows/Linux
        if event.num == 4 or event.delta > 0:
            self.canvas.yview_scroll(-1, "units")
        elif event.num == 5 or event.delta < 0:
            self.canvas.yview_scroll(1, "units")

    def add_sample(self):
        sample = SampleFrame(self.samples_frame, self.sample_id, remove_callback=self.remove_sample)
        sample.pack(fill=tk.X, pady=8, padx=10, anchor=tk.N)
        self.samples.append(sample)
        self.sample_id += 1

    def remove_sample(self, sample):
        if sample in self.samples:
            self.samples.remove(sample)

def main():
    if TKDND_AVAILABLE:
        root = TkinterDnD.Tk()
    else:
        root = tk.Tk()
    app = DepthRatioApp(root)
    root.mainloop()

if __name__ == "__main__":
    main() 