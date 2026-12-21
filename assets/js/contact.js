(function () {
  const form = document.getElementById('cf');
  if (!form) return;

  const msg = document.getElementById('cmsg');
  const btn = document.getElementById('cbtn');

  // Backend API URL (adjust path if needed)
  const API_ENDPOINT = 'http://127.0.0.1:8000/api/credits/contact/';

  function isValidEmail(email) {
    const emailRegex = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
    return emailRegex.test(email);
  }

  form.addEventListener('submit', async function (e) {
    e.preventDefault();

    const name = document.getElementById('n').value.trim();
    const email = document.getElementById('e').value.trim();
    const subject = document.getElementById('s') ? document.getElementById('s').value.trim() : '';
    const message = document.getElementById('m').value.trim();

    if (!name || !email || !message) {
      msg.style.color = '#c0392b';
      msg.textContent = '❌ Please fill in all required fields.';
      return;
    }

    if (!isValidEmail(email)) {
      msg.style.color = '#c0392b';
      msg.textContent = '❌ Please enter a valid email address.';
      return;
    }

    btn.disabled = true;
    btn.textContent = 'Sending...';
    msg.textContent = '';

    try {
      const response = await fetch(API_ENDPOINT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, email, subject, message })
      });

      const data = await response.json();

      if (response.ok) {
        msg.style.color = '#2e9e5b';
        msg.textContent = '✅ ' + (data.message || 'Message sent successfully!');
        form.reset();
      } else {
        throw new Error(data.error || 'Failed to submit message.');
      }
    } catch (err) {
      msg.style.color = '#c0392b';
      msg.textContent = '❌ ' + err.message;
    } finally {
      btn.disabled = false;
      btn.textContent = 'Send message';
    }
  });
})();