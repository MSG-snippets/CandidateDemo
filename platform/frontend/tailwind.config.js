export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      fontFamily: { sans: ['"Plus Jakarta Sans"', 'sans-serif'] },
      backgroundImage: {
        'app-gradient': 'linear-gradient(135deg, #0a0a0f 0%, #020203 100%)',
        'app-gradient-light': 'linear-gradient(135deg, #f8faff 0%, #EEF4FD 100%)',
        'brand-gradient': 'linear-gradient(110deg, #5F1EBE 0%, #0F5FDC 100%)',
      },
      colors: {
        // HCLTech palette. The `indigo` scale is remapped to HCLTech blue so the
        // existing indigo-* classes across the app pick up the brand colour.
        indigo: {
          50: '#EEF4FD',
          100: '#DCE8FB',
          200: '#B9D1F7',
          300: '#8DB3F1',
          400: '#5F93E8',
          500: '#2F78E3',
          600: '#0F5FDC',
          700: '#0B4DB3',
          800: '#0A3D8C',
          900: '#0E2F6B',
          950: '#0A1F45',
        },
        brand: {
          blue: '#0F5FDC',
          purple: '#5F1EBE',
          midnight: '#1A2B5A',
        },
        accent: '#0F5FDC',
        'accent-dim': 'rgba(15,95,220,0.15)',
        surface: 'rgba(255,255,255,0.05)',
        'surface-hover': 'rgba(255,255,255,0.08)',
        border: 'rgba(255,255,255,0.1)',
      },
    },
  },
  plugins: [],
}
