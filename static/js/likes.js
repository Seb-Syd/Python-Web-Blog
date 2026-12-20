import { getToken } from '/static/js/auth.js';

let likedPostIds = new Set();
let listenerAttached = false;

function updateButtonState(button, liked, count = null) {
  button.classList.toggle('btn-danger', liked);
  button.classList.toggle('btn-outline-danger', !liked);
  button.setAttribute('aria-pressed', String(liked));

  if (count !== null) {
    const countEl = button.querySelector('.like-count');
    if (countEl) {
      countEl.textContent = count;
    }
  }
}

export function syncLikeButtons() {
  document.querySelectorAll('.like-btn').forEach((button) => {
    const postId = Number(button.dataset.postId);
    updateButtonState(button, likedPostIds.has(postId));
  });
}

async function handleLikeClick(event) {
  const button = event.target.closest('.like-btn');
  if (!button) return;

  const token = getToken();
  if (!token) {
    window.location.href = '/login';
    return;
  }

  const postId = Number(button.dataset.postId);
  button.disabled = true;

  try {
    const response = await fetch(`/api/posts/${postId}/like`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (response.status === 401) {
      window.location.href = '/login';
      return;
    }

    if (!response.ok) {
      throw new Error('Failed to toggle like');
    }

    const data = await response.json();

    if (data.liked) {
      likedPostIds.add(data.post_id);
    } else {
      likedPostIds.delete(data.post_id);
    }

    updateButtonState(button, data.liked, data.likes);
  } catch (error) {
    console.error('Error toggling like:', error);
  } finally {
    button.disabled = false;
  }
}

export async function initLikes() {
  if (!listenerAttached) {
    document.addEventListener('click', handleLikeClick);
    listenerAttached = true;
  }

  const token = getToken();
  if (!token) return;

  try {
    const response = await fetch('/api/users/me/likes', {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    });

    if (response.ok) {
      const ids = await response.json();
      likedPostIds = new Set(ids);
      syncLikeButtons();
    }
  } catch (error) {
    console.error('Error fetching user likes:', error);
  }
}
