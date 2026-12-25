% Run make_charts.m from the project root and save every figure as PNG.
% Usage in MATLAB: cd to the project root, then run matlab/run_and_save.m

rootDir = fileparts(fileparts(mfilename('fullpath')));
cd(rootDir);
assert(isfile(fullfile(rootDir, 'data', 'videos.csv')), ...
    'data/videos.csv not found under project root.');
close all;

addpath(fullfile(rootDir, 'matlab'));
make_charts;

outDir = fullfile(rootDir, 'deliverables', 'matlab_figures');
if ~isfolder(outDir)
    mkdir(outDir);
end

figs = findall(0, 'Type', 'figure');
for i = 1:numel(figs)
    switch figs(i).Name
        case '播放量分布'
            figName = 'matlab_play_distribution.png';
        case '播放量Top10'
            figName = 'matlab_top10.png';
        case '点赞与播放关系'
            figName = 'matlab_like_vs_play.png';
        otherwise
            figName = sprintf('matlab_fig_%d.png', i);
    end
    outFile = fullfile(outDir, figName);
    saveas(figs(i), outFile);
    fprintf('Saved %s\n', outFile);
end

logFile = fullfile(outDir, 'matlab_run_log.txt');
fid = fopen(logFile, 'w');
fprintf(fid, 'MATLAB run OK\n');
fprintf(fid, 'Figures saved: %d\n', numel(figs));
fprintf(fid, 'Data file: %s\n', dataFile);
fprintf(fid, 'Rows: %d\n', height(T));
fclose(fid);
fprintf('MATLAB_RUN_OK figures=%d rows=%d\n', numel(figs), height(T));
