const token = (name) => `rgb(var(--${name}) / <alpha-value>)`

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      white: '#fff',
      page: token('page'),
      surface: token('surface'),
      sunken: token('sunken'),
      line: token('line'),
      'line-strong': token('line-strong'),
      ink: token('ink'),
      'ink-2': token('ink-2'),
      'ink-3': token('ink-3'),
      accent: token('accent'),
      'accent-hover': token('accent-hover'),
      'accent-soft': token('accent-soft'),
      good: token('good'),
      'good-soft': token('good-soft'),
      warn: token('warn'),
      'warn-soft': token('warn-soft'),
      bad: token('bad'),
      'bad-soft': token('bad-soft'),
    },
    extend: {
      fontFamily: { sans: ['"Inter Variable"', 'system-ui', 'sans-serif'] },
      borderRadius: { DEFAULT: '6px', md: '6px', lg: '8px', xl: '10px' },
      boxShadow: {
        panel: '0 1px 2px rgb(16 24 40 / 0.04)',
        pop: '0 8px 24px rgb(16 24 40 / 0.14)',
      },
    },
  },
  plugins: [],
}
