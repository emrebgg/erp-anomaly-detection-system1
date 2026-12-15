try {
  var p = JSON.parse(localStorage.getItem('masa.prefs') || '{}').state || {};
  var t = p.theme || 'system';
  var dark = t === 'dark' || (t === 'system' && matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.classList.toggle('dark', dark);
  if (p.density === 'compact') document.documentElement.dataset.density = 'compact';
  if (p.fontScale) document.documentElement.style.fontSize = p.fontScale * 100 + '%';
} catch (e) {}
