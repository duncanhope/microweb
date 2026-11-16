// Report comment: a comment's Report button (data-mw-report, in
// block_comment_single.html) opens #modal-report-comment (modal_report_comment.html),
// which loads the reasons from reports/views.py types and posts the report to
// submit. Ported from js/report-comment.js without jQuery. base.js imports it
// on pages with a Report button.

const { bootstrap } = window;

const modalEl = document.getElementById('modal-report-comment');
const form = document.getElementById('report-comment-form');

if (modalEl && form) {
  const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
  const type = form.elements.type;
  const note = form.elements.note;
  const submit = form.querySelector('[data-mw-report-submit]');
  const actions = form.querySelector('[data-mw-report-actions]');
  const close = form.querySelector('[data-mw-report-close]');
  const error = form.querySelector('[data-mw-report-error]');
  const success = form.querySelector('[data-mw-report-success]');
  let typesRequest = null;
  let activeButton = null;

  const showError = (message) => {
    error.textContent = message;
    error.hidden = false;
  };

  const setOptions = (options) => {
    type.replaceChildren(...options.map(([value, text]) => new Option(text, value)));
  };

  const errorMessage = async (response, fallback) => {
    try {
      return (await response.json()).error || fallback;
    } catch {
      return fallback;
    }
  };

  const loadTypes = async () => {
    typesRequest?.abort();
    typesRequest = new AbortController();
    try {
      const response = await fetch(form.dataset.typesUrl, { credentials: 'same-origin', signal: typesRequest.signal });
      if (!response.ok) throw response;
      const { reportTypes } = await response.json();
      setOptions([['', 'Choose a reason'], ...reportTypes.map((reportType) => [reportType.key, reportType.title])]);
      type.disabled = false;
    } catch (failure) {
      if (failure.name === 'AbortError') return;
      setOptions([['', 'Reasons unavailable']]);
      showError(failure instanceof Response
        ? await errorMessage(failure, 'Unable to load report reasons. Please try again.')
        : 'Unable to load report reasons. Please try again.');
    }
  };

  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-mw-report]');
    if (!button) return;
    activeButton = button;
    form.elements.commentId.value = button.dataset.mwReport;
    note.value = '';
    error.hidden = true;
    error.textContent = '';
    success.hidden = true;
    actions.hidden = false;
    close.hidden = true;
    setOptions([['', 'Loading reasons...']]);
    type.disabled = true;
    submit.disabled = true;
    modal.show();
    loadTypes();
  });

  type.addEventListener('change', () => {
    submit.disabled = !type.value;
  });

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!type.value) return;

    let submitted = false;
    submit.disabled = true;
    submit.textContent = 'Submitting...';
    error.hidden = true;
    error.textContent = '';
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        credentials: 'same-origin',
        body: new URLSearchParams(new FormData(form)),
      });
      if (!response.ok) {
        showError(await errorMessage(response, 'Unable to submit this report. Please try again.'));
        return;
      }
      submitted = true;
      success.hidden = false;
      type.disabled = true;
      actions.hidden = true;
      close.hidden = false;
      if (activeButton) {
        activeButton.textContent = 'Reported';
        activeButton.disabled = true;
      }
    } catch {
      showError('Unable to submit this report. Please try again.');
    } finally {
      submit.textContent = 'Submit report';
      submit.disabled = submitted || !type.value;
    }
  });
}
