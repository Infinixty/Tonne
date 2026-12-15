// Small progressive enhancement: confirm before leaving an unfinished upload.
document.addEventListener("DOMContentLoaded", () => {
  const uploadForm = document.querySelector('form[enctype="multipart/form-data"]');
  if (uploadForm) {
    uploadForm.addEventListener("submit", (event) => {
      const file = uploadForm.querySelector('input[type="file"]');
      if (!file || !file.files.length) {
        event.preventDefault();
        alert("Choose a video file first.");
      }
    });
  }
});
