export function validateIndianPhone(raw) {
  const value = (raw || '').trim();
  if (!value) {
    return { valid: false, error: 'Phone number is required.' };
  }
  if (/[^\d+\s\-().]/.test(value)) {
    return {
      valid: false,
      error: 'Invalid characters in phone number. Enter a 10-digit Indian mobile number (optional +91).',
    };
  }
  const cleaned = value.replace(/[\s\-().]/g, '');
  let digits = cleaned;
  if (cleaned.startsWith('+91')) {
    digits = cleaned.slice(3);
  } else if (cleaned.startsWith('91') && cleaned.length === 12) {
    digits = cleaned.slice(2);
  }
  if (!/^[6-9]\d{9}$/.test(digits)) {
    return {
      valid: false,
      error: 'Enter a valid 10-digit Indian mobile number starting with 6, 7, 8, or 9 (optional +91 or 91 prefix).',
    };
  }
  return { valid: true, normalized: `+91${digits}`, error: null };
}
