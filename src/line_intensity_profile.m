% 导入图片并分析直线上的灰度值
function line_intensity_profile()
    % 清除工作区和图形窗口
    clear;
    close all;
    
    % 导入图像
    [filename, pathname] = uigetfile({'*.jpg;*.png;*.bmp;*.tif', '图像文件 (*.jpg, *.png, *.bmp, *.tif)'}, '选择一张图片');
    if isequal(filename, 0) || isequal(pathname, 0)
        disp('用户取消了操作');
        return;
    end
    
    fullpath = fullfile(pathname, filename);
    img = imread(fullpath);
    
    % 如果是RGB图像，转换为灰度图
    if size(img, 3) == 3
        img_gray = rgb2gray(img);
    else
        img_gray = img;
    end
    
    % 显示图像
    figure('Name', '直线灰度分析', 'NumberTitle', 'off');
    imshow(img);
    title('在图像上拉一条直线 (点击并拖动)');
    
    % 让用户拉一条直线
    h = drawline('Color', 'r', 'LineWidth', 2);
    wait(h);
    
    % 获取直线的点
    line_points = h.Position;
    x1 = line_points(1, 1);
    y1 = line_points(1, 2);
    x2 = line_points(2, 1);
    y2 = line_points(2, 2);
    
    % 计算直线长度（像素为单位）
    line_length = sqrt((x2-x1)^2 + (y2-y1)^2);
    
    % 采样直线上的点
    num_points = round(line_length) * 2; % 采样点数为直线长度的两倍，确保采样足够密集
    x_line = linspace(x1, x2, num_points);
    y_line = linspace(y1, y2, num_points);
    
    % 获取每个点的灰度值
    % 将坐标四舍五入为最近的整数点，并确保在图像范围内
    x_line_round = round(x_line);
    y_line_round = round(y_line);
    x_line_round = max(1, min(x_line_round, size(img_gray, 2)));
    y_line_round = max(1, min(y_line_round, size(img_gray, 1)));
    
    % 获取直线上点的灰度值
    intensities = zeros(1, num_points);
    for i = 1:num_points
        intensities(i) = double(img_gray(y_line_round(i), x_line_round(i)));
    end
    
    % 距离数组（用于x轴）
    distances = linspace(0, line_length, num_points);
    
    % 创建新窗口显示灰度曲线
    figure('Name', '灰度值分布', 'NumberTitle', 'off');
    plot(distances, intensities, 'b-', 'LineWidth', 1.5);
    grid on;
    xlabel('距离 (像素)');
    ylabel('灰度值');
    title(sprintf('直线灰度值分布 (直线长度: %.2f 像素)', line_length));
    
    % 在命令窗口显示直线长度
    fprintf('直线长度: %.2f 像素\n', line_length);
end 