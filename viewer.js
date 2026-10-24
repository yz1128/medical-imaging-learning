(() => {
  const image = document.getElementById('slice-image');
  const status = document.getElementById('viewer-status');
  const index = document.getElementById('slice-index');
  const width = document.getElementById('window-width');
  const level = document.getElementById('window-level');
  let metadata;

  function selected(name) {
    return document.querySelector(`input[name="${name}"]:checked`).value;
  }

  function update() {
    if (!metadata) return;
    const axis = selected('axis');
    const dimension = { axial: 2, coronal: 1, sagittal: 0 }[axis];
    index.max = metadata.shape[dimension] - 1;
    if (Number(index.value) > Number(index.max)) index.value = index.max;
    document.getElementById('slice-index-value').value = index.value;
    document.getElementById('window-width-value').value = width.value;
    document.getElementById('window-level-value').value = level.value;
    document.getElementById('reading-index').textContent = `${index.value} / ${index.max}`;
    const query = new URLSearchParams({ axis, index: index.value, ww: width.value, wl: level.value, overlay: selected('overlay') });
    image.src = `/api/volume/slice?${query}`;
    status.textContent = '程序生成的体模切片';
  }

  document.querySelectorAll('.viewer-controls input').forEach(input => input.addEventListener('input', update));
  image.addEventListener('error', () => { status.textContent = '切片读取失败，请检查体模数据。'; });
  fetch('/api/volume/meta').then(async response => {
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.error || '体模数据读取失败');
    return payload;
  }).then(data => {
    metadata = data;
    document.getElementById('reading-spacing').textContent = `${data.spacing.join(' × ')} mm`;
    document.getElementById('reading-voxels').textContent = data.lesion_voxels.toLocaleString('zh-CN');
    document.getElementById('reading-volume').textContent = `${data.lesion_volume_ml.toFixed(4)} mL`;
    document.getElementById('reading-naive').textContent = `${data.naive_volume_ml.toFixed(4)} mL`;
    document.getElementById('reading-ratio').textContent = `${(data.lesion_volume_ml / data.naive_volume_ml).toFixed(4)} 倍`;
    document.getElementById('volume-comparison').textContent = `体素体积 ${data.voxel_volume_mm3} mm³：按 1 mm³ 粗算的体积仅为正确体积的 ${(1 / data.voxel_volume_mm3).toFixed(2)} 倍；体积只能由间距换算，不能数体素`;
    update();
  }).catch(error => { status.textContent = error.message; });
})();
