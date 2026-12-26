// Runs before the first paint, so dark mode does not flash white.
// A file rather than inline code, because the content security policy forbids inline scripts.
try {
  if (localStorage.getItem('theme') === 'dark') document.documentElement.classList.add('dark')
} catch { /* storage blocked */ }
