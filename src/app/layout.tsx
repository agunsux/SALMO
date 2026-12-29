import type { Metadata, Viewport } from 'next';
import localFont from 'next/font/local';
import './globals.css';
import { ThemeProvider } from '@/theme/context';
import { I18nProvider } from '@/i18n/context';
import { AuthProvider } from '@/lib/auth/AuthContext';
import { OddsFormatProvider } from '@/components/terminal/OddsFormatContext';
import { SITE_ORIGIN } from '@/lib/seo/metadata';
import { X_HANDLE } from '@/lib/config/community';
import { RegisterServiceWorker } from '@/components/brand/RegisterServiceWorker';

const inter = localFont({
  src: './fonts/InterVariable.woff2',
  weight: '400 600',
  style: 'normal',
  variable: '--font-inter',
  display: 'swap',
  fallback: ['-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
});

const plusJakarta = localFont({
  src: './fonts/PlusJakartaSans-Variable.woff2',
  weight: '600 800',
  style: 'normal',
  variable: '--font-jakarta',
  display: 'swap',
  fallback: ['-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
});

const jetbrainsMono = localFont({
  src: './fonts/JetBrainsMono-Variable.woff2',
  weight: '400 600',
  style: 'normal',
  variable: '--font-jetbrains',
  display: 'swap',
  fallback: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
});

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: '#141517',
};

export const metadata: Metadata = {
  metadataBase: new URL(SITE_ORIGIN),
  twitter: { card: 'summary_large_image', site: X_HANDLE, creator: X_HANDLE },
  applicationName: 'SALMO — Football Intelligence',
  icons: {
    icon: [
      { url: '/icons/favicon-32x32.png', sizes: '32x32', type: 'image/png' },
      { url: '/favicon.svg', sizes: 'any', type: 'image/svg+xml' },
    ],
    apple: [{ url: '/icons/apple-touch-icon.png', sizes: '180x180' }],
  },
  title: {
    default: 'SALMO — Quantitative Football Intelligence & Verified +EV Ledger',
    template: '%s | SALMO',
  },
  description:
    'Mathematical prematch football edge verified before kickoff with SHA-256 cryptographic seals, full Asian Goal Lines (0.75–4.25), quarter-line Asian Handicap, and a 100% public 1-Unit ledger.',
  appleWebApp: {
    capable: true,
    title: 'SALMO',
    statusBarStyle: 'black-translucent',
  },
  formatDetection: {
    telephone: false,
  },
};

const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem('salmo_editorial_theme');var mode=(t==='dark'||t==='light')?t:'dark';var r=document.documentElement;r.setAttribute('data-salmo-theme',mode);r.setAttribute('data-theme',mode);r.classList.toggle('light',mode==='light');r.classList.toggle('dark',mode==='dark');}catch(e){var r=document.documentElement;r.setAttribute('data-salmo-theme','dark');r.setAttribute('data-theme','dark');r.classList.add('dark');r.classList.remove('light');}})();`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      data-salmo-theme="dark"
      className={`${inter.variable} ${plusJakarta.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className={`${inter.className} antialiased`}>
        <RegisterServiceWorker />
        <ThemeProvider>
          <I18nProvider>
            <AuthProvider>
              <OddsFormatProvider>{children}</OddsFormatProvider>
            </AuthProvider>
          </I18nProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
