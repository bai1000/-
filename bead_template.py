# -*- coding: utf-8 -*-
"""
拼豆模板生成器【GUI版】
将图片转换为带色号编号的拼豆网格模板 + 色号对照表
支持手动选择图片、输出目录，自定义网格宽高
"""
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import os
import tkinter as tk
from tkinter import filedialog, messagebox

# ========== 拼豆色号调色板 (MARD/常见拼豆色号, RGB) ==========
# 格式: (色号, R, G, B)
BEAD_PALETTE = [
    # 白色/米白/灰色系
    ("H01", 255, 255, 255), ("H02", 245, 245, 240), ("H03", 235, 230, 220),
    ("H04", 220, 215, 205), ("H05", 200, 195, 185), ("H06", 180, 175, 168),
    ("H07", 160, 155, 150), ("H08", 140, 135, 130), ("H09", 115, 110, 105),
    ("H10", 90, 85, 82), ("H11", 65, 62, 60), ("H12", 40, 38, 36), ("H13", 20, 20, 20),
    # 肤色系
    ("S01", 255, 235, 220), ("S02", 255, 225, 205), ("S03", 250, 215, 190),
    ("S04", 245, 205, 175), ("S05", 235, 190, 160), ("S06", 220, 175, 145),
    ("S07", 205, 160, 130), ("S08", 185, 140, 110),
    # 粉色/红色系
    ("P01", 255, 230, 235), ("P02", 255, 210, 220), ("P03", 255, 190, 200),
    ("P04", 255, 165, 180), ("P05", 240, 140, 160), ("P06", 220, 115, 135),
    ("R01", 200, 80, 90), ("R02", 180, 55, 65), ("R03", 155, 40, 50), ("R04", 130, 30, 40),
    # 橙色/棕色系
    ("O01", 255, 220, 180), ("O02", 255, 200, 150), ("O03", 250, 180, 120),
    ("O04", 235, 155, 95), ("O05", 215, 130, 75), ("O06", 190, 105, 55),
    ("BR01", 165, 120, 85), ("BR02", 145, 100, 70), ("BR03", 125, 82, 55),
    ("BR04", 105, 68, 45), ("BR05", 85, 55, 38), ("BR06", 65, 42, 30),
    ("BR07", 180, 140, 100), ("BR08", 155, 115, 80), ("BR09", 130, 95, 65),
    # 黄色系
    ("Y01", 255, 250, 210), ("Y02", 255, 240, 170), ("Y03", 255, 225, 130),
    ("Y04", 250, 205, 90), ("Y05", 235, 185, 60), ("Y06", 215, 165, 40),
    ("Y07", 190, 140, 30),
    # 绿色系
    ("G01", 220, 240, 220), ("G02", 190, 225, 195), ("G03", 160, 210, 165),
    ("G04", 130, 190, 140), ("G05", 100, 170, 115), ("G06", 75, 145, 90),
    ("G07", 55, 120, 70), ("G08", 40, 95, 55), ("G09", 180, 200, 160),
    ("G10", 150, 175, 130), ("G11", 120, 150, 100), ("G12", 95, 125, 80),
    # 青色/蓝绿色系
    ("C01", 210, 235, 240), ("C02", 175, 215, 225), ("C03", 140, 195, 210),
    ("C04", 105, 170, 190), ("C05", 75, 145, 170), ("C06", 50, 120, 145),
    # 蓝色系
    ("B01", 220, 230, 250), ("B02", 190, 205, 240), ("B03", 160, 180, 225),
    ("B04", 130, 155, 210), ("B05", 100, 130, 195), ("B06", 75, 105, 175),
    ("B07", 55, 82, 150), ("B08", 40, 62, 125), ("B09", 140, 160, 200),
    ("B10", 110, 130, 180), ("B11", 85, 105, 155), ("B12", 60, 80, 130),
    # 紫色系
    ("V01", 230, 220, 240), ("V02", 210, 195, 230), ("V03", 185, 165, 215),
    ("V04", 160, 135, 195), ("V05", 135, 110, 175), ("V06", 110, 85, 150),
]


def rgb_to_lab(rgb):
    """简单的 RGB 到 Lab 近似转换 (用于颜色距离计算)"""
    r, g, b = [x / 255.0 for x in rgb]
    # gamma 校正
    r = ((r + 0.055) / 1.055) ** 2.4 if r > 0.04045 else r / 12.92
    g = ((g + 0.055) / 1.055) ** 2.4 if g > 0.04045 else g / 12.92
    b = ((b + 0.055) / 1.055) ** 2.4 if b > 0.04045 else b / 12.92
    # RGB to XYZ (D65)
    x = r * 0.4124 + g * 0.3576 + b * 0.1805
    y = r * 0.2126 + g * 0.7152 + b * 0.0722
    z = r * 0.0193 + g * 0.1192 + b * 0.9505
    x /= 0.95047; z /= 1.08883
    # XYZ to Lab
    x = x ** (1/3) if x > 0.008856 else (7.787 * x + 16/116)
    y = y ** (1/3) if y > 0.008856 else (7.787 * y + 16/116)
    z = z ** (1/3) if z > 0.008856 else (7.787 * z + 16/116)
    return (116 * y - 16, 500 * (x - y), 200 * (y - z))


# 预计算调色板 Lab
PALETTE_LAB = [rgb_to_lab((r, g, b)) for (_, r, g, b) in BEAD_PALETTE]
PALETTE_ARRAY = np.array([(r, g, b) for (_, r, g, b) in BEAD_PALETTE], dtype=np.float32)


def find_nearest_bead(rgb):
    """找到最接近的拼豆色号索引"""
    lab = rgb_to_lab(rgb)
    best_idx = 0
    best_dist = float('inf')
    for i, plab in enumerate(PALETTE_LAB):
        d = sum((a - b) ** 2 for a, b in zip(lab, plab))
        if d < best_dist:
            best_dist = d
            best_idx = i
    return best_idx


def find_nearest_bead_batch(pixels):
    """批量找到最接近的拼豆色号 (numpy 加速)"""
    # pixels: (N, 3) float32
    # 用加权 RGB 距离近似 (比逐像素 Lab 快很多)
    # 权重: 人眼对绿色最敏感
    diff = pixels[:, None, :] - PALETTE_ARRAY[None, :, :]  # (N, P, 3)
    # 加权欧氏距离
    weights = np.array([0.3, 0.59, 0.11], dtype=np.float32)
    dist = np.sum((diff ** 2) * weights, axis=2)  # (N, P)
    return np.argmin(dist, axis=1)


def make_bead_template(input_path, output_dir, grid_w=48, grid_h=64, cell_size=28):
    """
    生成拼豆模板
    grid_w, grid_h: 拼豆网格宽高 (颗数)
    cell_size: 模板图中每颗豆子的像素大小
    """
    os.makedirs(output_dir, exist_ok=True)

    # 1. 读取并预处理图片
    img = Image.open(input_path).convert("RGB")
    print(f"原图尺寸: {img.size}")

    # 裁剪到主体 - 取中间区域 (角色在中间)
    w, h = img.size
    left = int(w * 0.05)
    right = int(w * 0.95)
    top = int(h * 0.02)
    bottom = int(h * 0.98)
    img_cropped = img.crop((left, top, right, bottom))
    print(f"裁剪后尺寸: {img_cropped.size}")

    # 缩放到拼豆网格尺寸 (使用 LANCZOS 获得更好的降采样)
    img_small = img_cropped.resize((grid_w, grid_h), Image.LANCZOS)
    pixels = np.array(img_small, dtype=np.float32).reshape(-1, 3)

    # 2. 映射到拼豆色号
    indices = find_nearest_bead_batch(pixels)
    bead_grid = indices.reshape(grid_h, grid_w)

    # 统计使用的色号
    used_indices = sorted(set(indices.tolist()))
    print(f"使用色号数: {len(used_indices)}")

    # 3. 生成带编号的模板图
    margin = 40
    template_w = grid_w * cell_size + margin * 2
    template_h = grid_h * cell_size + margin * 2 + 60

    template = Image.new("RGB", (template_w, template_h), (255, 255, 255))
    draw = ImageDraw.Draw(template)

    # 尝试加载字体
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 10)
        font_title = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 18)
        font_small = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 9)
    except:
        try:
            font = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 10)
            font_title = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 18)
            font_small = ImageFont.truetype("C:/Windows/Fonts/simhei.ttf", 9)
        except:
            font = ImageFont.load_default()
            font_title = font
            font_small = font

    # 绘制网格和色号
    for row in range(grid_h):
        for col in range(grid_w):
            idx = bead_grid[row, col]
            code, r, g, b = BEAD_PALETTE[idx]
            x0 = margin + col * cell_size
            y0 = margin + row * cell_size
            x1 = x0 + cell_size
            y1 = y0 + cell_size

            draw.rectangle([x0, y0, x1, y1], fill=(r, g, b), outline=(180, 180, 180))

            luminance = 0.299 * r + 0.587 * g + 0.114 * b
            text_color = (0, 0, 0) if luminance > 140 else (255, 255, 255)

            simple_num = used_indices.index(idx) + 1
            text = str(simple_num)

            bbox = draw.textbbox((0, 0), text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = x0 + (cell_size - tw) // 2
            ty = y0 + (cell_size - th) // 2 - 1
            draw.text((tx, ty), text, fill=text_color, font=font)

    # 绘制行列标号
    for col in range(grid_w):
        if col % 5 == 0 or col == grid_w - 1:
            x = margin + col * cell_size + cell_size // 2
            text = str(col + 1)
            bbox = draw.textbbox((0, 0), text, font=font_small)
            tw = bbox[2] - bbox[0]
            draw.text((x - tw // 2, margin - 16), text, fill=(80, 80, 80), font=font_small)
            draw.text((x - tw // 2, margin + grid_h * cell_size + 4), text, fill=(80, 80, 80), font=font_small)

    for row in range(grid_h):
        if row % 5 == 0 or row == grid_h - 1:
            y = margin + row * cell_size + cell_size // 2
            text = str(row + 1)
            bbox = draw.textbbox((0, 0), text, font=font_small)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            draw.text((margin - 22, y - th // 2), text, fill=(80, 80, 80), font=font_small)
            draw.text((margin + grid_w * cell_size + 6, y - th // 2), text, fill=(80, 80, 80), font=font_small)

    title = f"拼豆模板  {grid_w} x {grid_h} 颗  (共 {len(used_indices)} 色)"
    draw.text((margin, template_h - 45), title, fill=(40, 40, 40), font=font_title)

    template_path = os.path.join(output_dir, "拼豆模板_带编号.png")
    template.save(template_path)
    print(f"模板图已保存: {template_path}")

    # 4. 生成纯颜色预览图 (无编号，看整体效果)
    preview = Image.new("RGB", (grid_w * cell_size + margin * 2, grid_h * cell_size + margin * 2), (255, 255, 255))
    pdraw = ImageDraw.Draw(preview)
    for row in range(grid_h):
        for col in range(grid_w):
            idx = bead_grid[row, col]
            code, r, g, b = BEAD_PALETTE[idx]
            x0 = margin + col * cell_size
            y0 = margin + row * cell_size
            x1 = x0 + cell_size
            y1 = y0 + cell_size
            pdraw.rectangle([x0, y0, x1, y1], fill=(r, g, b), outline=(200, 200, 200))
    preview_path = os.path.join(output_dir, "拼豆效果预览.png")
    preview.save(preview_path)
    print(f"预览图已保存: {preview_path}")

    # 5. 生成色号对照表
    counts = {}
    for idx in indices:
        counts[idx] = counts.get(idx, 0) + 1

    sorted_colors = sorted(used_indices, key=lambda i: counts.get(i, 0), reverse=True)

    cols_per_row = 4
    row_height = 50
    color_block_size = 36
    chart_w = 800
    chart_rows = (len(sorted_colors) + cols_per_row - 1) // cols_per_row
    chart_h = chart_rows * row_height + 80

    chart = Image.new("RGB", (chart_w, chart_h), (255, 255, 255))
    cdraw = ImageDraw.Draw(chart)

    cdraw.text((20, 15), "色号对照表", fill=(30, 30, 30), font=font_title)
    cdraw.text((20, 42), f"编号 -> 拼豆色号 -> 颜色预览 -> 使用数量", fill=(100, 100, 100), font=font_small)

    for i, idx in enumerate(sorted_colors):
        simple_num = used_indices.index(idx) + 1
        code, r, g, b = BEAD_PALETTE[idx]
        count = counts.get(idx, 0)

        col_pos = i % cols_per_row
        row_pos = i // cols_per_row
        x = 20 + col_pos * (chart_w // cols_per_row)
        y = 70 + row_pos * row_height

        cdraw.rectangle([x, y, x + color_block_size, y + color_block_size],
                        fill=(r, g, b), outline=(100, 100, 100))

        text_x = x + color_block_size + 10
        cdraw.text((text_x, y + 2), f"#{simple_num}", fill=(30, 30, 30), font=font)
        cdraw.text((text_x, y + 16), f"色号: {code}", fill=(60, 60, 60), font=font_small)
        cdraw.text((text_x, y + 28), f"RGB({r},{g},{b})  x{count}", fill=(90, 90, 90), font=font_small)

    chart_path = os.path.join(output_dir, "色号对照表.png")
    chart.save(chart_path)
    print(f"色号对照表已保存: {chart_path}")

    # 6. 保存文本版色号表
    txt_path = os.path.join(output_dir, "色号清单.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("=== 拼豆色号清单 ===\n")
        f.write(f"网格尺寸: {grid_w} x {grid_h} = {grid_w * grid_h} 颗\n")
        f.write(f"使用色号数: {len(used_indices)}\n\n")
        f.write(f"{'模板编号':<8}{'拼豆色号':<8}{'RGB':<16}{'使用数量':<8}\n")
        f.write("-" * 45 + "\n")
        for idx in sorted_colors:
            simple_num = used_indices.index(idx) + 1
            code, r, g, b = BEAD_PALETTE[idx]
            count = counts.get(idx, 0)
            f.write(f"#{simple_num:<7}{code:<8}{r},{g},{b:<12}{count}\n")
    print(f"色号清单已保存: {txt_path}")

    return template_path, preview_path, chart_path, txt_path


# ---------------- GUI界面代码 ----------------
class BeadGui:
    def __init__(self, root):
        self.root = root
        self.root.title("拼豆模板生成器 GUI版")
        self.root.geometry("520x280")

        self.img_path = tk.StringVar()
        self.out_dir = tk.StringVar()
        self.grid_w = tk.StringVar(value="48")
        self.grid_h = tk.StringVar(value="64")

        # 选择图片
        tk.Label(root, text="输入图片:").grid(row=0, column=0, padx=8, pady=8, sticky="w")
        tk.Entry(root, textvariable=self.img_path, width=42).grid(row=0, column=1, padx=8, pady=8)
        tk.Button(root, text="选择图片", command=self.select_image).grid(row=0, column=2, padx=4, pady=8)

        # 输出文件夹
        tk.Label(root, text="输出文件夹:").grid(row=1, column=0, padx=8, pady=8, sticky="w")
        tk.Entry(root, textvariable=self.out_dir, width=42).grid(row=1, column=1, padx=8, pady=8)
        tk.Button(root, text="选择目录", command=self.select_outdir).grid(row=1, column=2, padx=4, pady=8)

        # 网格宽高
        tk.Label(root, text="网格宽度(颗):").grid(row=2, column=0, padx=8, pady=8, sticky="w")
        tk.Entry(root, textvariable=self.grid_w, width=10).grid(row=2, column=1, padx=8, pady=8, sticky="w")

        tk.Label(root, text="网格高度(颗):").grid(row=2, column=1, padx=8, pady=8, sticky="e")
        tk.Entry(root, textvariable=self.grid_h, width=10).grid(row=2, column=1, padx=120, pady=8, sticky="e")

        # 生成按钮
        tk.Button(root, text="🚀 生成拼豆模板", command=self.run_generate, bg="#4488dd", fg="white", font=("",12)).grid(row=4, column=0, columnspan=3, pady=20)

    def select_image(self):
        fp = filedialog.askopenfilename(
            title="选择要转换的图片",
            filetypes=[("图片文件", "*.jpg *.jpeg *.png *.bmp"), ("所有文件", "*.*")]
        )
        if fp:
            self.img_path.set(fp)

    def select_outdir(self):
        dp = filedialog.askdirectory(title="选择输出保存文件夹")
        if dp:
            self.out_dir.set(dp)

    def run_generate(self):
        img_p = self.img_path.get().strip()
        out_p = self.out_dir.get().strip()
        try:
            gw = int(self.grid_w.get())
            gh = int(self.grid_h.get())
        except ValueError:
            messagebox.showerror("参数错误", "网格宽高必须输入数字！")
            return

        if not img_p or not os.path.exists(img_p):
            messagebox.showwarning("提示", "请先选择一张有效的图片！")
            return
        if not out_p or not os.path.exists(out_p):
            messagebox.showwarning("提示", "请先选择输出文件夹！")
            return
        if gw < 10 or gh <10:
            messagebox.showwarning("提示","网格宽高建议大于等于10！")
            return

        try:
            make_bead_template(img_p, out_p, grid_w=gw, grid_h=gh, cell_size=28)
            messagebox.showinfo("完成！", f"模板全部生成完毕！\n保存在：{out_p}")
        except Exception as e:
            messagebox.showerror("生成失败", f"发生错误：{str(e)}")


if __name__ == "__main__":
    main_root = tk.Tk()
    app = BeadGui(main_root)
    main_root.mainloop()