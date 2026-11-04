export const LEGACY_STATE_NOTICE = 'Önceki sürümlerde bazı kayıt durumları otomatik doldurulabiliyordu. Yeniden incelemeden önce fatura, ödeme, teslim/iade ve iş artışı durumlarını asıl kayıtlarla karşılaştırın. Bu kayıt, hangi durumların otomatik doldurulduğunu belirlemek için yeterli bilgi taşımıyor.'

export function mayHaveDefaultedStates(version: string): boolean {
  if (!/^\d+\.\d+\.\d+$/.test(version)) return false
  const [major, minor, patch] = version.split('.').map(Number)
  return major === 1 && (minor < 9 || minor === 9 && patch < 2)
}
