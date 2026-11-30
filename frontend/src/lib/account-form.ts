export const phonePattern = /^\+?[0-9]{6,22}$/;
export const emailPattern = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function validNewPassword(password: string) {
  const length = [...password].length;
  return length >= 6 && length <= 256;
}
