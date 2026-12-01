import type { Metadata, Viewport } from 'next';
import { Inter, JetBrains_Mono, Plus_Jakarta_Sans } from 'next/font/google';
import './globals.css';
import { ThemeProvider } from '@/theme/context';
import { I18nProvider } from '@/i18n/context';
import { AuthProvider } from '@/lib/auth/AuthContext';
import { OddsFormatProvider } from '@/components/terminal/OddsFormatContext';
import { SITE_ORIGIN } from '@/lib/seo/metadata';

const inter = Inter({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  variable: '--font-inter',
  display: 'swap',
});

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ['latin'],
  weight: ['600', '700', '800'],
  variable: '--font-jakarta',
  display: 'swap',
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  variable: '--font-jetbrains',
  display: 'swap',
});

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#F6F3EC' },
    { media: '(prefers-color-scheme: dark)', color: '#161513' },
  ],
};

export const metadata: Metadata = {
  metadataBase: new URL(SITE_ORIGIN),
  applicationName: 'SALMO — Football Intelligence',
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

const THEME_INIT_SCRIPT = `(function(){try{var t=localStorage.getItem('salmo_editorial_theme');var mode=(t==='dark'||t==='light')?t:'light';document.documentElement.setAttribute('data-salmo-theme',mode);}catch(e){document.documentElement.setAttribute('data-salmo-theme','light');}})();`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      data-salmo-theme="light"
      className={`${inter.variable} ${plusJakarta.variable} ${jetbrainsMono.variable}`}
      suppressHydrationWarning
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className={`${inter.className} antialiased`}>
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
