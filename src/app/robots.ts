import { MetadataRoute } from 'next';
import { SITE_ORIGIN } from '@/lib/seo/metadata';

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: '*',
      allow: '/',
      disallow: ['/api/', '/auth/', '/dashboard', '/admin'],
    },
    sitemap: `${SITE_ORIGIN}/sitemap.xml`,
  };
}
