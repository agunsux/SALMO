import Script from 'next/script';

export function AdSlot({ slotId, format }: { slotId?: string; format: 'horizontal' | 'rectangle' }) {
  const client = process.env.NEXT_PUBLIC_ADSENSE_CLIENT;
  if (!client || !/^ca-pub-\d{16}$/.test(client) || !slotId || !/^\d+$/.test(slotId)) return null;
  return <aside aria-label="Advertisement" className="bento-card my-8 p-4">
    <p className="mb-2 font-quant text-xs uppercase text-[var(--text-secondary)]">Advertisement</p>
    <Script id="salmo-adsense" src={`https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${client}`}
      strategy="afterInteractive" crossOrigin="anonymous" async />
    <ins className="adsbygoogle" style={{ display: 'block', minHeight: format === 'rectangle' ? 250 : 90 }}
      data-ad-client={client} data-ad-slot={slotId} data-ad-format={format} data-full-width-responsive="true" />
    <Script id={`salmo-adsense-${slotId}`} strategy="afterInteractive">
      {`(window.adsbygoogle = window.adsbygoogle || []).push({});`}
    </Script>
  </aside>;
}
