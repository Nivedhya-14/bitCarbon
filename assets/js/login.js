(function () {
  const a = Auth.get();
  if (a) { location.replace(Auth.home(a.role)); return; }

  const $ = id => document.getElementById(id);
  const f = $('login'), r = $('register'), err = $('err'), rerr = $('rerr');

  function swap(toRegister) {
    f.classList.toggle('hide', toRegister);
    r.classList.toggle('hide', !toRegister);
    err.textContent = ''; rerr.textContent = '';
  }
  $('toReg').onclick = () => swap(true);
  $('toLogin').onclick = () => swap(false);

  f.addEventListener('submit', async function (e) {
    e.preventDefault();
    err.textContent = '';
    try {
      const d = await api('/auth/login/', {
        method: 'POST',
        body: JSON.stringify({ username: f.elements.u.value.trim(), password: f.elements.p.value })
      });
      Auth.save(d);
      location.href = Auth.home(d.role);
    } catch (ex) {
      err.textContent = ex.message;
    }
  });

  r.addEventListener('submit', async function (e) {
    e.preventDefault();
    rerr.textContent = '';
    try {
      const d = await api('/auth/register/', {
        method: 'POST',
        body: JSON.stringify({
          username: r.elements.ru.value.trim(),
          email: r.elements.re.value.trim(),
          wallet: r.elements.rw.value.trim(),
          password: r.elements.rp.value,
          confirm: r.elements.rc.value
        })
      });
      Auth.save(d);               // signed in straight after registering
      location.href = Auth.home(d.role);
    } catch (ex) {
      rerr.textContent = ex.message;
    }
  });
})();
