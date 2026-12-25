% MATLAB 读取 Python 爬虫导出的 CSV 并绘图
% 用法：在 MATLAB 中运行本脚本（工作目录切到项目根目录）
% 数据文件优先 data/videos.csv（真实爬取），否则用示例数据

if isfile('data/videos.csv')
    dataFile = 'data/videos.csv';
else
    dataFile = 'data/sample_videos.csv';
end
T = readtable(dataFile, 'TextType', 'string');
fprintf('读取 %s，共 %d 条视频\n', dataFile, height(T));

% ---- 图1：播放量分布直方图 ----
figure('Name', '播放量分布');
histogram(T.play / 10000, 20, 'FaceColor', [0 0.63 0.84]);
xlabel('播放量（万）'); ylabel('视频数量');
title('B站健身视频播放量分布');
grid on;

% ---- 图2：播放量 Top10 横向柱状图 ----
[~, idx] = sort(T.play, 'descend');
top = T(idx(1:min(10, height(T))), :);
figure('Name', '播放量Top10');
barh(flip(top.play) / 10000, 'FaceColor', [0.98 0.45 0.60]);
yticks(1:height(top));
yticklabels(flip(top.author));
xlabel('播放量（万）');
title('健身视频播放量 Top10（按UP主标注）');
grid on;

% ---- 图3：点赞-播放散点图（互动率观察）----
figure('Name', '点赞与播放关系');
scatter(T.play / 10000, T.like / 10000, 40, 'filled');
xlabel('播放量（万）'); ylabel('点赞量（万）');
title('点赞量 vs 播放量');
grid on;
