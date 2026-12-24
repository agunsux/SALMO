import styles from './SalmoBrandLogo.module.css';

type Props = {
  variant: 'header' | 'footer' | 'stacked' | 'mark';
  surface?: 'auto' | 'dark' | 'light';
  align?: 'start' | 'center';
  markSize?: 24 | 32;
};

export function SalmoBrandLogo({ variant, surface = 'auto', align = 'start', markSize = 24 }: Props) {
  const size = { header: 28, footer: 24, stacked: 48, mark: markSize }[variant];

  return (
    <span translate="no" className={`notranslate ${styles.logo} ${styles[variant]} font-display font-bold`} data-salmo-brand={variant} data-surface={surface} data-align={align}>
      <span className={styles.symbol} data-size={size} aria-hidden="true">
        {/* Both variants share the exact same geometry; CSS follows the editorial theme before hydration. */}
        {/* eslint-disable @next/next/no-img-element */}
        <img src="/brand/salmo-symbol-dark.svg" width={size} height={size} alt="" className={styles.dark} />
        <img src="/brand/salmo-symbol-light.svg" width={size} height={size} alt="" className={styles.light} />
        {/* eslint-enable @next/next/no-img-element */}
      </span>
      <span className={variant === 'mark' ? 'sr-only' : styles.wordmark}>SALMO</span>
    </span>
  );
}