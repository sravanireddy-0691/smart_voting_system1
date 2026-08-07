function castVote(candidateId, candidateName) {
    if(!confirm("Are you sure you want to cast your vote for: " + candidateName + "?\nThis action cannot be undone.")) {
        return;
    }

    const formData = new FormData();
    formData.append('candidate_id', candidateId);

    fetch('/cast-vote', {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        if(data.status === 'success') {
            window.location.href = data.redirect;
        } else {
            alert("Error: " + data.message);
            window.location.reload();
        }
    })
    .catch(error => {
        console.error('Error casting vote:', error);
        alert('An unexpected error occurred. Please try again.');
    });
}