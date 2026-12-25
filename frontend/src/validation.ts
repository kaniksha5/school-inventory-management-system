export function setEmailValidationMessage(input: HTMLInputElement): void {
  input.setCustomValidity(
    input.validity.valueMissing
      ? 'Enter your email address.'
      : 'Enter a valid email address (for example, name@school.edu).',
  );
}

export function clearEmailValidationMessage(input: HTMLInputElement): void {
  input.setCustomValidity('');
}
