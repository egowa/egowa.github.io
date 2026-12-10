// 코드 블록 복사 버튼
document.addEventListener('click', e => {
  const b = e.target.closest('[data-copy]'); if (!b) return;
  const code = b.closest('.code').querySelector('pre code, pre');
  navigator.clipboard.writeText(code.innerText.replace(/\n$/, '')).then(() => {
    const t = b.textContent; b.textContent = '복사했어요'; setTimeout(() => (b.textContent = t), 1400);
  });
});
