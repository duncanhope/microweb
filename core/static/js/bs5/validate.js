const wired = new WeakSet();

export function validateOnSubmit(form) {
  if (wired.has(form)) return;
  wired.add(form);
  form.addEventListener('submit', (event) => {
    const fields = [...form.elements].filter((field) => field.willValidate);
    for (const field of fields) {
      if (field.required && 'value' in field) field.setCustomValidity(field.value.trim() ? '' : 'empty');
      field.classList.toggle('is-invalid', !field.validity.valid);
    }
    const invalid = fields.find((field) => !field.validity.valid);
    if (invalid) {
      event.preventDefault();
      event.stopImmediatePropagation();
      invalid.focus();
    }
  });
  form.addEventListener('input', (event) => {
    const field = event.target;
    if (field.classList.contains('is-invalid') && field.value.trim()) {
      field.setCustomValidity('');
      field.classList.remove('is-invalid');
    }
  });
}

for (const form of document.querySelectorAll('form[data-mw-validate]')) validateOnSubmit(form);
