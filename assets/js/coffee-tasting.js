(() => {
  const controls = document.querySelector('#coffee-diary-controls');
  if (!controls) return;

  const storageKey = 'coffee-tasting-diary-v1';
  const day = document.querySelector('#coffee-day');
  const diary = document.querySelector('#coffee-diary');
  const notes = document.querySelector('#coffee-notes');
  const radios = Array.from(controls.querySelectorAll('input[name="coffee-stars"]'));
  const progress = document.querySelector('#coffee-progress');
  const status = document.querySelector('#coffee-status');
  const fallback = document.querySelector('#coffee-copy-fallback');
  const buttons = Array.from(document.querySelectorAll('[data-coffee-day]'));
  let entries = {};
  let storageAvailable = true;

  try {
    const stored = JSON.parse(localStorage.getItem(storageKey));
    if (stored && typeof stored === 'object' && !Array.isArray(stored)) entries = stored;
  } catch {
    storageAvailable = false;
  }

  function ratingFor(key) {
    const rating = entries[key]?.rating;
    return Number.isInteger(rating) && rating >= 1 && rating <= 5 ? rating : 0;
  }

  function refreshRatings() {
    const rating = ratingFor(day.value);
    for (const radio of radios) {
      radio.checked = Number(radio.value) === rating;
      radio.parentElement.classList.toggle('is-filled', Number(radio.value) <= rating);
    }
    let count = 0;
    for (const button of buttons) {
      const key = button.dataset.coffeeDay;
      const savedRating = ratingFor(key);
      if (savedRating) count += 1;
      button.textContent = savedRating ? `${savedRating} / 5 stars · Edit tasting` : 'Log tasting';
      const order = day.options[Number(key) - 1].textContent.trim();
      button.setAttribute('aria-label', savedRating ? `Edit ${order}, rated ${savedRating} out of 5` : `Log ${order}`);
    }
    progress.textContent = `${count} of ${day.options.length} drinks rated.`;
  }

  function showDay() {
    const savedNotes = entries[day.value]?.notes;
    notes.value = typeof savedNotes === 'string' ? savedNotes : '';
    refreshRatings();
    fallback.hidden = true;
    status.textContent = storageAvailable ? 'Entries are saved in this browser.' : 'Browser storage is unavailable. Copy entries before leaving.';
  }

  function save(rating) {
    if (rating || notes.value.trim()) entries[day.value] = { rating, notes: notes.value };
    else delete entries[day.value];
    try {
      localStorage.setItem(storageKey, JSON.stringify(entries));
      storageAvailable = true;
    } catch {
      storageAvailable = false;
    }
    fallback.hidden = true;
    status.textContent = storageAvailable ? 'Entries are saved in this browser.' : 'Browser storage is unavailable. Copy entries before leaving.';
    refreshRatings();
  }

  day.addEventListener('change', showDay);
  notes.addEventListener('input', () => save(ratingFor(day.value)));
  for (const radio of radios) {
    radio.addEventListener('change', () => save(Number(radio.value)));
  }
  document.querySelector('#coffee-clear-rating').addEventListener('click', () => save(0));
  for (const button of buttons) {
    button.addEventListener('click', () => {
      day.value = button.dataset.coffeeDay;
      showDay();
      diary.scrollIntoView();
      day.focus({ preventScroll: true });
    });
    button.hidden = false;
  }
  document.querySelector('#coffee-copy').addEventListener('click', async () => {
    const title = day.selectedOptions[0].textContent.trim();
    const rating = ratingFor(day.value);
    const entry = [title, rating ? `Rating: ${rating}/5 stars` : 'Not rated', notes.value.trim()].filter(Boolean).join('\n');
    try {
      await navigator.clipboard.writeText(entry);
      status.textContent = 'Diary entry copied.';
      fallback.hidden = true;
    } catch {
      fallback.value = entry;
      fallback.hidden = false;
      fallback.select();
      status.textContent = 'Automatic copy was unavailable. Copy the selected entry.';
    }
  });
  controls.hidden = false;
  showDay();
})();
