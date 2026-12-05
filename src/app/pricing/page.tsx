import { redirect } from 'next/navigation';
import { MONETIZATION_ENABLED } from '@/config/entitlements';

export default function LegacyPricingRedirect() {
  if (!MONETIZATION_ENABLED) {
    redirect('/en/pricing');
  }
  redirect('/en/pricing');
}
