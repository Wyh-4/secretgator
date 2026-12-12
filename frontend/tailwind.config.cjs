/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        canvas: '#0b0d10',
        panel: '#11151b',
        elevated: '#151b23',
        line: '#1f2630',
        ink: '#e6edf3',
        muted: '#8b98a5',
        accent: {
          DEFAULT: '#22d3ee',
          soft: '#67e8f9',
          deep: '#0e7490',
        },
        violet: {
          DEFAULT: '#a78bfa',
          soft: '#c4b5fd',
        },
        danger: '#f87171',
        success: '#34d399',
        warn: '#fbbf24',
      },
      fontFamily: {
        sans: ['system-ui', 'Inter', 'Segoe UI', 'Microsoft YaHei', 'sans-serif'],
        mono: ['ui-monospace', 'Cascadia Code', 'Consolas', 'SFMono-Regular', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 0 1px rgba(34, 211, 238, 0.35), 0 0 24px -6px rgba(34, 211, 238, 0.45)',
        'glow-violet': '0 0 0 1px rgba(167, 139, 250, 0.35), 0 0 24px -6px rgba(167, 139, 250, 0.45)',
        drawer: '-24px 0 48px -24px rgba(0, 0, 0, 0.8)',
      },
      transitionTimingFunction: {
        swift: 'cubic-bezier(0.22, 1, 0.36, 1)',
      },
    },
  },
  plugins: [],
};
