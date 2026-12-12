<script>
  // The Render Error probe (story 013): after its call answers, the page fails to draw on purpose, so a page error is
  // recorded. Reloading the window recovers (decision 009).
  throw new Error('The page was made to fail on purpose. Reload the window to recover.');
</script>
