import { permanentRedirect } from 'next/navigation';
import { MONETIZATION_ENABLED } from '@/config/entitlements';

export default function LegacyPricingRedirect() {
  if (!MONETIZATION_ENABLED) {
    permanentRedirect('/en/pricing');
  }
  permanentRedirect('/en/pricing');
}
