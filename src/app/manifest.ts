import type { MetadataRoute } from 'next';

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'SALMO — Football Intelligence',
    short_name: 'SALMO',
    description:
      'Independent quantitative football market efficiency intelligence with SHA-256 pre-kickoff verification across 4 transparent markets.',
    start_url: '/en',
    scope: '/',
    display: 'standalone',
    orientation: 'portrait-primary',
    background_color: '#161513',
    theme_color: '#C85A32',
    categories: ['sports', 'utilities', 'education'],
    icons: [
      {
        src: '/icon.svg',
        sizes: 'any',
        type: 'image/svg+xml',
        purpose: 'any',
      },
      {
        src: '/icon.svg',
        sizes: '512x512',
        type: 'image/svg+xml',
        purpose: 'maskable',
      },
    ],
  };
}
