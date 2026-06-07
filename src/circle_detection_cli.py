import cv2
import numpy as np
import matplotlib.pyplot as plt
import argparse

# python 程序名.py 输入图像路径 [参数选项]
# 实例： python 程序名.py image.tif --output result.jpg --data circles.csv --min_radius 20 --max_radius 150 --param1 60 --param2 40

def detect_circles(image_path, output_path, min_radius=10, max_radius=100, param1=50, param2=30):
    """
    使用霍夫变换检测图像中的圆
    
    参数:
        image_path: 输入图像路径
        output_path: 输出图像路径
        min_radius: 最小圆半径
        max_radius: 最大圆半径
        param1: Canny边缘检测的高阈值
        param2: 霍夫变换的累加器阈值
    
    返回:
        circles: 检测到的圆的数据 [[x, y, r], ...]
    """
    # 读取图像
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"无法读取图像: {image_path}")
    
    # 保存原始图像副本用于绘制
    color_img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    
    # 预处理图像 - 高斯模糊
    blurred = cv2.GaussianBlur(img, (5, 5), 0)
    
    # 边缘检测
    edges = cv2.Canny(blurred, param1 // 2, param1)
    
    # 霍夫圆变换
    circles = cv2.HoughCircles(
        edges,
        cv2.HOUGH_GRADIENT,
        dp=1,  # 累加器的分辨率
        minDist=20,  # 圆心之间的最小距离
        param1=param1,  # Canny边缘检测的高阈值
        param2=param2,  # 累加器阈值
        minRadius=min_radius,
        maxRadius=max_radius
    )
    
    # 圆数据和可视化结果
    result_circles = []
    
    if circles is not None:
        # 四舍五入为整数
        circles = np.round(circles[0, :]).astype("int")
        
        # 绘制检测到的圆
        for (x, y, r) in circles:
            result_circles.append((x, y, r))
            # 绘制圆周
            cv2.circle(color_img, (x, y), r, (0, 255, 0), 2)
            # 绘制圆心
            cv2.circle(color_img, (x, y), 2, (0, 0, 255), 3)

        # 输出检测结果
        print(f"检测到 {len(circles)} 个圆:")
        for i, (x, y, r) in enumerate(circles):
            print(f"圆 {i+1}: 圆心=({x}, {y}), 半径={r}")
    else:
        print("未检测到圆")
    
    # 保存结果图像
    cv2.imwrite(output_path, color_img)
    print(f"已保存标注图像到: {output_path}")
    
    # 显示结果
    plt.figure(figsize=(10, 5))
    
    plt.subplot(1, 2, 1)
    plt.imshow(img, cmap='gray')
    plt.title('原始图像')
    
    plt.subplot(1, 2, 2)
    plt.imshow(cv2.cvtColor(color_img, cv2.COLOR_BGR2RGB))
    plt.title('检测结果')
    
    plt.tight_layout()
    plt.show()
    
    return result_circles

def save_circle_data(circles, output_path):
    """保存圆的数据到文本文件"""
    with open(output_path, 'w') as f:
        f.write("圆心X,圆心Y,半径\n")
        for x, y, r in circles:
            f.write(f"{x},{y},{r}\n")
    print(f"已保存圆数据到: {output_path}")

if __name__ == "__main__":
    # 命令行参数解析
    parser = argparse.ArgumentParser(description='使用霍夫变换检测圆')
    parser.add_argument('input', help='输入图像路径')
    parser.add_argument('--output', help='输出图像路径', default='output_circles.jpg')
    parser.add_argument('--data', help='输出圆数据的文本文件路径', default='circle_data.csv')
    parser.add_argument('--min_radius', type=int, default=10, help='最小圆半径')
    parser.add_argument('--max_radius', type=int, default=100, help='最大圆半径')
    parser.add_argument('--param1', type=int, default=50, help='Canny边缘检测的高阈值')
    parser.add_argument('--param2', type=int, default=30, help='霍夫变换的累加器阈值')
    
    args = parser.parse_args()
    
    # 检测圆
    circles = detect_circles(
        args.input, 
        args.output,
        min_radius=args.min_radius,
        max_radius=args.max_radius,
        param1=args.param1,
        param2=args.param2
    )
    
    # 保存圆数据
    if circles:
        save_circle_data(circles, args.data)
