(() => {
  const lab = document.querySelector('.dice-lab');
  const board = lab.querySelector('.dice-board');
  const reference = new Set([8, 9, 14, 15]);
  const original = [8, 9, 14, 16];
  const labels = {hit: '圈对', extra: '多圈', missed: '漏圈', empty: '背景'};
  const marks = {hit: '✓', extra: '＋', missed: '○', empty: '·'};
  const cells = Array.from({length: 24}, (_, i) => {
    const cell = document.createElement('button');
    cell.type = 'button';
    cell.addEventListener('click', () => {
      if (prediction.has(i)) prediction.delete(i);
      else prediction.add(i);
      draw();
    });
    board.append(cell);
    return cell;
  });
  let prediction = new Set(original);
  function draw() {
    let hits = 0;
    cells.forEach((cell, i) => {
      const selected = prediction.has(i);
      const state = reference.has(i) ? (selected ? 'hit' : 'missed') : (selected ? 'extra' : 'empty');
      if (state === 'hit') hits++;
      cell.dataset.state = state;
      cell.textContent = marks[state];
      cell.setAttribute('aria-pressed', String(selected));
      cell.setAttribute('aria-label', `第 ${Math.floor(i/6)+1} 行第 ${i%6+1} 列，${labels[state]}`);
    });
    const total = reference.size + prediction.size;
    const score = (2 * hits / total).toFixed(2);
    const sign = Math.round(200 * hits / total) * total === 200 * hits ? '=' : '≈';
    lab.querySelector('.dice-score').textContent = `Dice ${sign} ${score}`;
    lab.querySelector('.dice-counts').textContent = `参考 ${reference.size} 格，预测 ${prediction.size} 格，重合 ${hits} 格。`;
    lab.querySelector('.dice-math').textContent = `2 × ${hits} ÷ (${reference.size} ＋ ${prediction.size}) ${sign} ${score}`;
  }
  lab.querySelector('[data-dice-reset]').addEventListener('click', () => {
    prediction = new Set(original);
    draw();
  });
  draw();
})();
