import { heroui } from '@heroui/react';

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
    './node_modules/@heroui/theme/dist/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        // Semantic tokens (flipped via CSS vars in src/index.css):
        // bg-card / text-ink / text-muted / text-faint work in both modes.
        card: 'rgb(var(--kb-card) / <alpha-value>)',
        ink: 'rgb(var(--kb-ink) / <alpha-value>)',
        muted: 'rgb(var(--kb-muted) / <alpha-value>)',
        faint: 'rgb(var(--kb-faint) / <alpha-value>)',
      },
      fontFamily: {
        sans: ['-apple-system', 'BlinkMacSystemFont', 'Geist', 'Inter', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['JetBrains Mono', 'SF Mono', 'Fira Code', 'Menlo', 'monospace'],
      },
    },
  },
  plugins: [
    heroui({
      defaultTheme: 'dark',
      themes: {
        dark: {
          colors: {
            // Single unified near-black for the whole app (was pure #000000).
            background: '#09090b',
            foreground: '#f4f4f6',
            content1: '#0e0e12',
            content2: '#141419',
            content3: '#1b1b22',
            content4: '#23232c',
            divider: 'rgba(255, 255, 255, 0.08)',
            focus: '#ffffff',
            default: {
              50: '#0a0a0d',
              100: '#131317',
              200: '#1c1c22',
              300: '#272730',
              400: '#71717e',
              500: '#a1a1ae',
              600: '#d4d4dc',
              700: '#e4e4eb',
              800: '#f4f4f7',
              900: '#ffffff',
              DEFAULT: '#1c1c22',
              foreground: '#f4f4f6',
            },
            primary: {
              50: '#ffffff',
              100: '#f4f4f5',
              200: '#e4e4e7',
              300: '#d4d4d8',
              400: '#a1a1aa',
              500: '#ffffff',
              600: '#e4e4e7',
              700: '#d4d4d8',
              800: '#a1a1aa',
              900: '#71717a',
              DEFAULT: '#ffffff',
              foreground: '#000000',
            },
            secondary: {
              50: '#18181b',
              100: '#27272a',
              DEFAULT: '#27272a',
              foreground: '#ffffff',
            },
            success: {
              DEFAULT: '#10b981',
              foreground: '#ffffff',
            },
            warning: {
              DEFAULT: '#f59e0b',
              foreground: '#000000',
            },
            danger: {
              DEFAULT: '#ef4444',
              foreground: '#ffffff',
            },
          },
        },
        light: {
          colors: {
            background: '#fafafa',
            foreground: '#09090b',
            content1: '#ffffff',
            content2: '#f4f4f5',
            content3: '#e4e4e7',
            content4: '#d4d4d8',
            divider: 'rgba(0, 0, 0, 0.08)',
            focus: '#09090b',
            primary: {
              50: '#f4f4f5',
              100: '#e4e4e7',
              200: '#d4d4d8',
              300: '#a1a1aa',
              400: '#71717a',
              500: '#27272a',
              600: '#18181b',
              700: '#09090b',
              800: '#040405',
              900: '#000000',
              DEFAULT: '#09090b',
              foreground: '#ffffff',
            },
            secondary: {
              50: '#fafafa',
              100: '#f4f4f5',
              DEFAULT: '#f4f4f5',
              foreground: '#18181b',
            },
            default: {
              50: '#fafafa',
              100: '#f4f4f5',
              200: '#e4e4e7',
              300: '#d4d4d8',
              400: '#a1a1aa',
              500: '#71717a',
              600: '#52525b',
              700: '#3f3f46',
              800: '#27272a',
              900: '#18181b',
              DEFAULT: '#f4f4f5',
              foreground: '#09090b',
            },
            success: {
              DEFAULT: '#10b981',
              foreground: '#ffffff',
            },
            warning: {
              DEFAULT: '#f59e0b',
              foreground: '#000000',
            },
            danger: {
              DEFAULT: '#ef4444',
              foreground: '#ffffff',
            },
          },
        },
      },
    }),
  ],
};
