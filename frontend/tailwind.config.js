/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      colors: {
        ivory: {
          50: '#FAF9F6',
          100: '#F5F3EE',
          200: '#EAE6DD',
          300: '#DCD7CB',
        },
        slateink: {
          900: '#1C242B',
          700: '#334155',
          500: '#64748B',
          400: '#94A3B8',
        },
        sage: {
          50: '#EFF5F2',
          100: '#DCE9E2',
          600: '#2F5E4E',
          700: '#244A3D',
          800: '#1B382E',
        },
        steel: {
          50: '#EFF6FA',
          600: '#3B6E8C',
        },
        ochre: {
          50: '#FDF6EA',
          600: '#B7791F',
        },
        crimson: {
          50: '#FDF2F2',
          600: '#B83B3B',
        },
      },
    },
  },
  plugins: [],
}
