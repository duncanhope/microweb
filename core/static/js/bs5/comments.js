import { SimpleEditor, initEditors, selectedText } from './simpleEditor.js';

class Comments {
  constructor(root) {
    this.root = root;
    this.replyBox = root.querySelector('[data-mw-reply-default]');
    const template = root.querySelector('template[data-mw-reply-template]');
    const source = template ? template.content : this.replyBox;
    this.template = source?.querySelector('[data-mw-editor]')?.cloneNode(true);
    this.open = null;
    this.selection = '';

    // A click can clear the selection before the click event, so keep it from pointerdown.
    document.addEventListener('pointerdown', (event) => {
      if (event.target.closest('[data-mw-reply], #post-a-reply-handle')) this.selection = selectedText();
    });
    root.addEventListener('click', (event) => {
      const button = event.target.closest('[data-mw-reply]');
      if (button) this.toggle(button);
    });
    root.addEventListener('reset', (event) => {
      if (this.open?.box.contains(event.target)) this.close();
    });

    const handle = document.getElementById('post-a-reply-handle');
    if (handle && this.replyBox) handle.addEventListener('click', (event) => this.replyToPage(event));

    if (root.hasAttribute('data-mw-open-highlighted')) {
      const button = root.querySelector('.mw-comments-highlighted [data-mw-reply]');
      if (button) this.openBox(button, { focus: false });
    }
  }

  takeSelection() {
    const text = this.selection || selectedText();
    this.selection = '';
    return text;
  }

  toggle(button) {
    const wasOpen = this.open?.button === button;
    const quote = this.takeSelection();
    this.close();
    if (!wasOpen) this.openBox(button, { quote });
  }

  openBox(button, { quote = '', focus = true } = {}) {
    if (!this.template) return;
    const { action, ref, commentId, source, numAttachments } = button.dataset;
    const editor = this.template.cloneNode(true);
    editor.dataset.source = source || '';
    editor.dataset.numAttachments = numAttachments || '0';
    const form = editor.querySelector('form');
    form.action = action;
    form.elements.namedItem('id').value = commentId || '';
    form.elements.namedItem('inReplyTo').value = ref || '';

    const box = document.createElement('div');
    box.className = 'mw-comment-box';
    box.append(editor);
    button.closest('.mw-comment-actions').after(box);
    button.setAttribute('aria-expanded', 'true');
    if (this.replyBox) this.replyBox.hidden = true;

    const simple = new SimpleEditor(editor);
    this.open = { button, box };
    if (source) {
      form.querySelector('[data-mw-submit]').textContent = 'Save changes';
      this.loadMarkdown(simple.textarea, source);
    } else if (ref && quote) {
      simple.insertQuote(quote);
    }
    if (focus) simple.textarea.focus();
  }

  async loadMarkdown(textarea, source) {
    const placeholder = textarea.placeholder;
    textarea.placeholder = 'Loading... Please wait...';
    try {
      const response = await fetch(source + 'source/', { credentials: 'same-origin' });
      if (response.ok) textarea.value = (await response.json()).data.markdown;
    } catch {
    }
    textarea.placeholder = placeholder;
  }

  close() {
    if (!this.open) return;
    this.open.box.remove();
    this.open.button.setAttribute('aria-expanded', 'false');
    this.open = null;
    if (this.replyBox) this.replyBox.hidden = false;
  }

  replyToPage(event) {
    event.preventDefault();
    const quote = this.takeSelection();
    this.close();
    const editor = this.replyBox.querySelector('[data-mw-editor]').mwEditor;
    if (quote) editor.insertQuote(quote);
    if (location.hash !== '#reply') history.pushState(null, '', '#reply');
    const focus = () => {
      this.replyBox.scrollIntoView();
      editor.textarea.focus({ preventScroll: true });
    };
    const drawer = document.getElementById('mw-metabar');
    const offcanvas = drawer && window.bootstrap?.Offcanvas.getInstance(drawer);
    if (offcanvas && drawer.classList.contains('show')) {
      // Bootstrap focuses the drawer button once the drawer has gone; focus the box after that.
      drawer.addEventListener('hidden.bs.offcanvas', focus, { once: true });
      offcanvas.hide();
    } else {
      focus();
    }
  }
}

const root = document.querySelector('[data-mw-comments]');
if (root) new Comments(root);
initEditors();
