/** @type {import('tailwindcss').Config} */
const defaultTheme = require("tailwindcss/defaultTheme");

module.exports = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
  	extend: {
  		colors: {
  			background: {
  				DEFAULT: '#0B0B0C',
  				elevated: '#121214',
  				overlay: '#18181B',
  				hover: '#1A1A1E'
  			},
  			canvas: {
  				DEFAULT: '#0B0B0C',
  				subtle: '#121214'
  			},
  			surface: {
  				DEFAULT: '#121214',
  				elevated: '#18181B',
  				pressed: '#1E1E22'
  			},
  			border: {
  				DEFAULT: 'rgba(255, 255, 255, 0.08)',
  				strong: 'rgba(255, 255, 255, 0.16)',
  				focus: '#C6F432',
  				error: '#EF4444'
  			},
  			line: {
  				DEFAULT: 'rgba(255, 255, 255, 0.08)',
  				strong: 'rgba(255, 255, 255, 0.16)'
  			},
  			'line-strong': 'rgba(255, 255, 255, 0.16)',
  			text: {
  				DEFAULT: '#FFFFFF',
  				muted: '#A1A1AA',
  				subtle: '#71717A',
  				inverse: '#0B0B0C'
  			},
  			ink: {
  				DEFAULT: '#FFFFFF',
  				muted: '#A1A1AA',
  				subtle: '#71717A'
  			},
  			muted: {
  				'30': 'rgba(161, 161, 170, 0.3)',
  				DEFAULT: '#A1A1AA'
  			},
  			subtle: '#71717A',
  			elevated: '#18181B',
  			midnight: {
  				DEFAULT: '#0B0B0C',
  				dark: '#070708',
  				card: '#121214',
  				elevated: '#18181B',
  				hover: '#1A1A1E',
  				border: 'rgba(255, 255, 255, 0.08)'
  			},
  			lime: {
  				DEFAULT: '#C6F432',
  				hover: '#B5E327',
  				pressed: '#A4D21C',
  				dark: '#0B0B0C',
  				glow: 'rgba(198, 244, 50, 0.35)',
  				soft: 'rgba(198, 244, 50, 0.12)'
  			},
  			accent: {
  				DEFAULT: '#C6F432',
  				hover: '#B5E327',
  				pressed: '#A4D21C',
  				soft: 'rgba(198, 244, 50, 0.12)',
  				glow: 'rgba(198, 244, 50, 0.35)'
  			},
  			accentWarm: {
  				DEFAULT: '#FBBF24',
  				soft: 'rgba(251, 191, 36, 0.12)'
  			},
  			accentCool: {
  				DEFAULT: '#38BDF8',
  				soft: 'rgba(56, 189, 248, 0.12)'
  			},
  			destructive: {
  				DEFAULT: '#F87171',
  				hover: '#FCA5A5',
  				pressed: '#EF4444',
  				soft: 'rgba(248, 113, 113, 0.12)'
  			},
  			success: {
  				DEFAULT: '#34D399',
  				soft: 'rgba(52, 211, 153, 0.12)'
  			},
  			warning: {
  				DEFAULT: '#FBBF24',
  				soft: 'rgba(251, 191, 36, 0.12)'
  			},
  			danger: {
  				DEFAULT: '#F87171',
  				soft: 'rgba(248, 113, 113, 0.12)'
  			},
  			info: {
  				DEFAULT: '#38BDF8',
  				soft: 'rgba(56, 189, 248, 0.12)'
  			},
  			severity: {
  				critical: '#F87171',
  				criticalSoft: 'rgba(248, 113, 113, 0.12)',
  				high: '#FB923C',
  				highSoft: 'rgba(251, 146, 60, 0.12)',
  				medium: '#FBBF24',
  				mediumSoft: 'rgba(251, 191, 36, 0.12)',
  				low: '#38BDF8',
  				lowSoft: 'rgba(56, 189, 248, 0.12)',
  				info: '#A1A1AA',
  				infoSoft: 'rgba(161, 161, 170, 0.12)'
  			},
  			status: {
  				running: '#34D399',
  				queued: '#FBBF24',
  				completed: '#34D399',
  				failed: '#F87171',
  				cancelled: '#A1A1AA',
  				partial: '#FBBF24'
  			},
  			sidebar: {
  				DEFAULT: 'hsl(var(--sidebar-background))',
  				foreground: 'hsl(var(--sidebar-foreground))',
  				primary: 'hsl(var(--sidebar-primary))',
  				'primary-foreground': 'hsl(var(--sidebar-primary-foreground))',
  				accent: 'hsl(var(--sidebar-accent))',
  				'accent-foreground': 'hsl(var(--sidebar-accent-foreground))',
  				border: 'hsl(var(--sidebar-border))',
  				ring: 'hsl(var(--sidebar-ring))'
  			}
  		},
  		fontFamily: {
  			sans: [
  				'var(--font-manrope)',
                    ...defaultTheme.fontFamily.sans
                ],
  			mono: [
  				'var(--font-jetbrains-mono)',
                    ...defaultTheme.fontFamily.mono
                ],
  			display: [
  				'var(--font-manrope)',
                    ...defaultTheme.fontFamily.sans
                ],
  			serif: [
  				'Newsreader',
  				'Playfair Display',
  				'Georgia',
  				'serif'
  			]
  		},
  		fontSize: {
  			'display-xl': [
  				'clamp(2.5rem, 5vw, 4rem)',
  				{
  					lineHeight: '1.1',
  					letterSpacing: '-0.02em',
  					fontWeight: '700'
  				}
  			],
  			'display-lg': [
  				'clamp(2rem, 4vw, 3rem)',
  				{
  					lineHeight: '1.15',
  					letterSpacing: '-0.015em',
  					fontWeight: '600'
  				}
  			],
  			'display-md': [
  				'clamp(1.5rem, 3vw, 2.25rem)',
  				{
  					lineHeight: '1.2',
  					letterSpacing: '-0.01em',
  					fontWeight: '600'
  				}
  			],
  			'display-sm': [
  				'clamp(1.25rem, 2.5vw, 1.75rem)',
  				{
  					lineHeight: '1.25',
  					letterSpacing: '-0.005em',
  					fontWeight: '600'
  				}
  			],
  			'heading-xl': [
  				'1.5rem',
  				{
  					lineHeight: '1.3',
  					letterSpacing: '-0.01em',
  					fontWeight: '600'
  				}
  			],
  			'heading-lg': [
  				'1.25rem',
  				{
  					lineHeight: '1.35',
  					letterSpacing: '-0.005em',
  					fontWeight: '600'
  				}
  			],
  			'heading-md': [
  				'1.125rem',
  				{
  					lineHeight: '1.4',
  					fontWeight: '600'
  				}
  			],
  			'heading-sm': [
  				'1rem',
  				{
  					lineHeight: '1.45',
  					fontWeight: '600'
  				}
  			],
  			'body-lg': [
  				'1.125rem',
  				{
  					lineHeight: '1.6',
  					fontWeight: '400'
  				}
  			],
  			'body-md': [
  				'1rem',
  				{
  					lineHeight: '1.6',
  					fontWeight: '400'
  				}
  			],
  			'body-sm': [
  				'0.875rem',
  				{
  					lineHeight: '1.55',
  					fontWeight: '400'
  				}
  			],
  			'body-xs': [
  				'0.8125rem',
  				{
  					lineHeight: '1.5',
  					fontWeight: '400'
  				}
  			],
  			'label-lg': [
  				'0.875rem',
  				{
  					lineHeight: '1.5',
  					fontWeight: '500'
  				}
  			],
  			'label-md': [
  				'0.8125rem',
  				{
  					lineHeight: '1.5',
  					fontWeight: '500'
  				}
  			],
  			'label-sm': [
  				'0.75rem',
  				{
  					lineHeight: '1.45',
  					fontWeight: '500'
  				}
  			],
  			'label-xs': [
  				'0.6875rem',
  				{
  					lineHeight: '1.4',
  					fontWeight: '500',
  					letterSpacing: '0.02em',
  					textTransform: 'uppercase'
  				}
  			],
  			'code-sm': [
  				'0.8125rem',
  				{
  					lineHeight: '1.55',
  					fontWeight: '400'
  				}
  			],
  			'code-xs': [
  				'0.75rem',
  				{
  					lineHeight: '1.5',
  					fontWeight: '400'
  				}
  			]
  		},
  		spacing: {
  			'0': '0',
  			'1': '0.125rem',
  			'2': '0.25rem',
  			'3': '0.375rem',
  			'4': '0.5rem',
  			'5': '0.625rem',
  			'6': '0.75rem',
  			'7': '0.875rem',
  			'8': '1rem',
  			'9': '1.25rem',
  			'10': '1.5rem',
  			'11': '1.75rem',
  			'12': '2rem',
  			'14': '2.5rem',
  			'16': '3rem',
  			'18': '3.5rem',
  			'20': '4rem',
  			'24': '5rem',
  			'28': '6rem',
  			'32': '7rem'
  		},
  		borderRadius: {
  			none: '0',
  			xs: '0.25rem',
  			sm: '0.375rem',
  			md: '0.5rem',
  			lg: '0.625rem',
  			xl: '0.75rem',
  			'2xl': '1rem',
  			'3xl': '1.5rem',
  			full: '9999px'
  		},
  		boxShadow: {
  			xs: '0 1px 2px 0 rgba(0, 0, 0, 0.3)',
  			sm: '0 1px 3px 0 rgba(0, 0, 0, 0.35), 0 1px 2px -1px rgba(0, 0, 0, 0.35)',
  			md: '0 4px 6px -1px rgba(0, 0, 0, 0.4), 0 2px 4px -2px rgba(0, 0, 0, 0.3)',
  			lg: '0 10px 15px -3px rgba(0, 0, 0, 0.45), 0 4px 6px -4px rgba(0, 0, 0, 0.35)',
  			xl: '0 20px 25px -5px rgba(0, 0, 0, 0.5), 0 8px 10px -6px rgba(0, 0, 0, 0.4)',
  			'2xl': '0 25px 50px -12px rgba(0, 0, 0, 0.55)',
  			inner: 'inset 0 2px 4px 0 rgba(0, 0, 0, 0.4)',
  			focus: '0 0 0 2px #080C14, 0 0 0 4px #C6F432',
  			'focus-inset': 'inset 0 0 0 2px #C6F432',
  			glow: '0 0 24px -4px rgba(198, 244, 50, 0.35)',
  			'glow-subtle': '0 0 16px -4px rgba(198, 244, 50, 0.2)',
  			'elevation-1': '0 1px 2px 0 rgba(0, 0, 0, 0.3)',
  			'elevation-2': '0 4px 8px -2px rgba(0, 0, 0, 0.35), 0 2px 4px -2px rgba(0, 0, 0, 0.25)',
  			'elevation-3': '0 12px 24px -4px rgba(0, 0, 0, 0.45), 0 4px 8px -4px rgba(0, 0, 0, 0.3)',
  			'elevation-4': '0 24px 48px -8px rgba(0, 0, 0, 0.5), 0 8px 16px -8px rgba(0, 0, 0, 0.35)',
  			'glass-sm': '0 2px 8px -2px rgba(0, 0, 0, 0.4), 0 0 0 1px rgba(255, 255, 255, 0.05)',
  			'glass-md': '0 8px 32px -8px rgba(0, 0, 0, 0.5), 0 0 0 1px rgba(255, 255, 255, 0.06)',
  			'glass-lg': '0 20px 48px -12px rgba(0, 0, 0, 0.6), 0 0 0 1px rgba(255, 255, 255, 0.08)',
  			'glass-xl': '0 32px 64px -16px rgba(0, 0, 0, 0.7), 0 0 0 1px rgba(255, 255, 255, 0.1)'
  		},
  		transitionDuration: {
  			'0': '0ms',
  			'50': '50ms',
  			'75': '75ms',
  			'100': '100ms',
  			'150': '150ms',
  			'200': '200ms',
  			'250': '250ms',
  			'300': '300ms',
  			'350': '350ms',
  			'400': '400ms',
  			'500': '500ms',
  			'700': '700ms',
  			'1000': '1000ms'
  		},
  		transitionTimingFunction: {
  			'ease-in': 'cubic-bezier(0.4, 0, 1, 1)',
  			'ease-out': 'cubic-bezier(0, 0, 0.2, 1)',
  			'ease-in-out': 'cubic-bezier(0.4, 0, 0.2, 1)',
  			spring: 'cubic-bezier(0.34, 1.56, 0.64, 1)',
  			bounce: 'cubic-bezier(0.68, -0.55, 0.265, 1.55)',
  			smooth: 'cubic-bezier(0.22, 1, 0.36, 1)'
  		},
  		keyframes: {
  			'fade-in': {
  				'0%': {
  					opacity: '0'
  				},
  				'100%': {
  					opacity: '1'
  				}
  			},
  			'fade-out': {
  				'0%': {
  					opacity: '1'
  				},
  				'100%': {
  					opacity: '0'
  				}
  			},
  			'slide-up': {
  				'0%': {
  					opacity: '0',
  					transform: 'translateY(8px)'
  				},
  				'100%': {
  					opacity: '1',
  					transform: 'translateY(0)'
  				}
  			},
  			'slide-down': {
  				'0%': {
  					opacity: '0',
  					transform: 'translateY(-8px)'
  				},
  				'100%': {
  					opacity: '1',
  					transform: 'translateY(0)'
  				}
  			},
  			'slide-in-right': {
  				'0%': {
  					opacity: '0',
  					transform: 'translateX(16px)'
  				},
  				'100%': {
  					opacity: '1',
  					transform: 'translateX(0)'
  				}
  			},
  			'slide-in-left': {
  				'0%': {
  					opacity: '0',
  					transform: 'translateX(-16px)'
  				},
  				'100%': {
  					opacity: '1',
  					transform: 'translateX(0)'
  				}
  			},
  			'scale-in': {
  				'0%': {
  					opacity: '0',
  					transform: 'scale(0.96)'
  				},
  				'100%': {
  					opacity: '1',
  					transform: 'scale(1)'
  				}
  			},
  			'scale-out': {
  				'0%': {
  					opacity: '1',
  					transform: 'scale(1)'
  				},
  				'100%': {
  					opacity: '0',
  					transform: 'scale(0.96)'
  				}
  			},
  			shimmer: {
  				'0%': {
  					backgroundPosition: '-200% 0'
  				},
  				'100%': {
  					backgroundPosition: '200% 0'
  				}
  			},
  			'pulse-soft': {
  				'0%, 100%': {
  					opacity: '1'
  				},
  				'50%': {
  					opacity: '0.6'
  				}
  			},
  			'spin-slow': {
  				'0%': {
  					transform: 'rotate(0deg)'
  				},
  				'100%': {
  					transform: 'rotate(360deg)'
  				}
  			},
  			'glass-reveal': {
  				'0%': {
  					opacity: '0',
  					backdropFilter: 'blur(0px)',
  					transform: 'translateY(4px) scale(0.98)'
  				},
  				'100%': {
  					opacity: '1',
  					backdropFilter: 'blur(16px)',
  					transform: 'translateY(0) scale(1)'
  				}
  			}
  		},
  		animation: {
  			'fade-in': 'fade-in 200ms ease-out',
  			'fade-in-fast': 'fade-in 100ms ease-out',
  			'fade-in-slow': 'fade-in 400ms ease-out',
  			'fade-out': 'fade-out 150ms ease-in',
  			'slide-up': 'slide-up 200ms ease-out',
  			'slide-down': 'slide-down 200ms ease-out',
  			'slide-in-right': 'slide-in-right 200ms ease-out',
  			'slide-in-left': 'slide-in-left 200ms ease-out',
  			'scale-in': 'scale-in 180ms ease-out',
  			'scale-out': 'scale-out 150ms ease-in',
  			shimmer: 'shimmer 2s linear infinite',
  			'pulse-soft': 'pulse-soft 2s ease-in-out infinite',
  			'spin-slow': 'spin-slow 2s linear infinite',
  			'glass-reveal': 'glass-reveal 300ms cubic-bezier(0.22, 1, 0.36, 1) forwards'
  		},
  		zIndex: {
  			'0': '0',
  			'10': '10',
  			'20': '20',
  			'30': '30',
  			'40': '40',
  			'50': '50',
  			dropdown: '100',
  			sticky: '200',
  			overlay: '300',
  			modal: '400',
  			popover: '500',
  			tooltip: '600',
  			toast: '700'
  		},
  		backdropBlur: {
  			xs: '2px',
  			sm: '4px',
  			md: '8px',
  			lg: '12px',
  			xl: '16px',
  			'2xl': '24px'
  		},
  		backgroundImage: {
  			'grid-subtle': 'linear-gradient(to right, rgba(148, 163, 184, 0.03) 1px, transparent 1px), linear-gradient(to bottom, rgba(148, 163, 184, 0.03) 1px, transparent 1px)',
  			'radial-glow': 'radial-gradient(ellipse 80% 60% at 50% -10%, rgba(198, 244, 50, 0.08), transparent 70%)',
  			'lime-beam': 'radial-gradient(ellipse 75% 50% at 50% 55%, rgba(198, 244, 50, 0.14) 0%, rgba(198, 244, 50, 0.04) 45%, rgba(11, 11, 12, 0) 100%)',
  			'fluted-grid': 'repeating-linear-gradient(90deg, transparent, transparent 36px, rgba(255, 255, 255, 0.035) 36px, rgba(255, 255, 255, 0.035) 37px)'
  		}
  	}
  },
  plugins: [],
};