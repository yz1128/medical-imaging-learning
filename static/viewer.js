(() => {
  const image = document.getElementById('slice-image');
  const status = document.getElementById('viewer-status');
  const caseSelect = document.getElementById('dataset-case');
  const overlaySelect = document.getElementById('overlay-select');
  const index = document.getElementById('slice-index');
  const width = document.getElementById('window-width');
  const level = document.getElementById('window-level');
  const warning = document.getElementById('dataset-warning');
  const roiReadings = document.getElementById('roi-readings');
  const orientationHint = document.getElementById('orientation-hint');
  const ORIENTATIONS = {
    axial: '上=前，下=后，左=患者右，右=患者左',
    coronal: '上=头，下=足，左=患者右，右=患者左',
    sagittal: '上=头，下=足，左=前，右=后',
  };
  let metadata;
  let requestNumber = 0;

  function axis() {
    return document.querySelector('input[name="axis"]:checked').value;
  }

  function setOptions(options) {
    overlaySelect.replaceChildren(...options.map(([value, label]) => new Option(label, value)));
  }

  function readingRow(list, label, value) {
    const row = document.createElement('div');
    const term = document.createElement('dt');
    const description = document.createElement('dd');
    term.textContent = label;
    description.textContent = value;
    row.append(term, description);
    list.append(row);
  }

  function showReadings(data) {
    document.getElementById('reading-spacing').textContent = `${data.axcodes.join(' × ')}：${data.spacing.join(' × ')} mm`;
    document.getElementById('phantom-readings').hidden = !data.synthetic;
    document.getElementById('volume-comparison').hidden = !data.synthetic;
    roiReadings.hidden = data.synthetic;
    if (data.synthetic) {
      document.getElementById('reading-voxels').textContent = data.lesion_voxels.toLocaleString('zh-CN');
      document.getElementById('reading-volume').textContent = `${data.lesion_volume_ml.toFixed(4)} mL`;
      document.getElementById('reading-naive').textContent = `${data.naive_volume_ml.toFixed(4)} mL`;
      document.getElementById('reading-ratio').textContent = `${(data.lesion_volume_ml / data.naive_volume_ml).toFixed(4)} 倍`;
      document.getElementById('volume-comparison').textContent = `体素体积 ${data.voxel_volume_mm3} mm³：按 1 mm³ 粗算的体积仅为正确体积的 ${(1 / data.voxel_volume_mm3).toFixed(2)} 倍；体积只能由间距换算，不能数体素`;
      roiReadings.replaceChildren();
    } else {
      roiReadings.replaceChildren();
      data.rois.forEach(roi => {
        const title = document.createElement('h3');
        title.textContent = roi.name;
        title.style.borderLeft = `4px solid ${roi.color}`;
        const list = document.createElement('dl');
        readingRow(list, '体素数', roi.voxels.toLocaleString('zh-CN'));
        readingRow(list, '正确体积', `${roi.volume_ml.toFixed(4)} mL`);
        readingRow(list, '按 1mm³ 粗算', `${roi.naive_ml.toFixed(4)} mL`);
        readingRow(list, '粗算 / 正确', `${(1 / data.voxel_volume_mm3).toFixed(4)} 倍`);
        roiReadings.append(title, list);
      });
    }
  }

  let lastAxis = null;
  let sliceFrame = null;

  function showSlice() {
    sliceFrame = null;
    if (!metadata) return;
    const query = new URLSearchParams({ case: metadata.case, axis: lastAxis, index: index.value,
      ww: width.value, wl: level.value, overlay: overlaySelect.value });
    image.src = `/api/volume/slice?${query}`;
    status.textContent = `${metadata.label} 切片`;
  }

  function update(event) {
    if (!metadata) return;
    const currentAxis = axis();
    if (currentAxis !== lastAxis) {
      const dimension = metadata.axes[currentAxis];
      index.max = metadata.shape[dimension] - 1;
      // 换轴时回到该方向的中间层，否则会停在上一个轴的层号上（常落在体边缘）
      index.value = Math.floor((metadata.shape[dimension] - 1) / 2);
      lastAxis = currentAxis;
      if (orientationHint) orientationHint.textContent = ORIENTATIONS[currentAxis];
    }
    if (Number(index.value) > Number(index.max)) index.value = index.max;
    document.getElementById('slice-index-value').value = index.value;
    document.getElementById('window-width-value').value = width.value;
    document.getElementById('window-level-value').value = level.value;
    document.getElementById('reading-index').textContent = `${index.value} / ${index.max}`;
    if (event?.target.type === 'range') {
      if (sliceFrame === null) sliceFrame = requestAnimationFrame(showSlice);
    } else {
      if (sliceFrame !== null) cancelAnimationFrame(sliceFrame);
      showSlice();
    }
  }

  async function loadCase() {
    const current = ++requestNumber;
    metadata = undefined;
    status.textContent = '正在读取数据集…';
    try {
      const response = await fetch(`/api/volume/meta?${new URLSearchParams({ case: caseSelect.value })}`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || '数据集读取失败');
      if (current !== requestNumber) return;
      metadata = data;
      warning.textContent = data.synthetic
        ? '程序生成的体模数据，非患者影像'
        : '真实公开数据集（TCIA NSCLC-Radiomics），已去标识，仅用于学习，不用于临床判断';
      image.alt = `${data.label} 的影像切片`;
      setOptions(data.synthetic
        ? [['none', '无'], ['mask', '专家掩膜'], ['pred', '预测掩膜']]
        : [['none', '无'], ...data.rois.map(roi => [`roi:${roi.name}`, roi.name])]);
      lastAxis = null;
      showReadings(data);
      update();
    } catch (error) {
      if (current === requestNumber) status.textContent = error.message;
    }
  }

  document.querySelectorAll('input[name="axis"], #slice-index, #window-width, #window-level')
    .forEach(input => input.addEventListener('input', update));
  overlaySelect.addEventListener('change', update);
  caseSelect.addEventListener('change', loadCase);
  document.querySelectorAll('.window-presets button').forEach(button => {
    button.addEventListener('click', () => {
      width.value = button.dataset.ww;
      level.value = button.dataset.wl;
      update();
    });
  });
  image.addEventListener('error', () => { status.textContent = '切片读取失败，请检查数据文件。'; });
  fetch('/api/volume/cases').then(async response => {
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || '数据集列表读取失败');
    caseSelect.replaceChildren(...payload.cases.map(item => new Option(item.label, item.id)));
    loadCase();
  }).catch(error => { status.textContent = error.message; });
})();
