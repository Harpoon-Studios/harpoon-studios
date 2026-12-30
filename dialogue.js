// Amplify proxies this path to the signup API. Local previews stay offline.
const endpoint = location.hostname.endsWith('.amplifyapp.com') || ['harpoon-studios.com', 'www.harpoon-studios.com'].includes(location.hostname)
  ? '/api' : ''
const topics = [
  ['Who are you?', 'I’m Pescha! I’m a fish, and this suit lets me come ashore to meet people like you. The boots took some getting used to.'],
  ['What is Harpoon Studios?', 'We’re a little game studio. The crew makes games and I keep watch for visitors. You’re the first one I’ve spotted today!'],
  ['What games are you working on?', 'Have you seen Tomeagotchi or Deadhand? Those are two projects in the crew’s workshop. I’ll let them tell you when they’re ready to show more.'],
  ['Can I join a mailing list?', 'I’d love to send you a postcard from the pier! Enter your email and I’ll send you a confirmation link.'],
  ['Let’s play THUMBS', null, 'https://thumbs.harpoon-studios.com/'],
]

export function createDialogue(onChange) {
  const panel = document.querySelector('#conversation')
  const speech = panel.querySelector('p')
  const choices = panel.querySelector('ol')
  const trigger = document.querySelector('#talk')
  const form = panel.querySelector('form')
  const status = form.querySelector('output')
  const submit = form.querySelector('button')
  form.onsubmit = async event => {
    event.preventDefault()
    if (!endpoint) {
      status.textContent = 'Preview only. Signups aren’t open yet.'
      return
    }
    submit.disabled = true
    status.textContent = 'Sending…'
    try {
      const result = await fetch(endpoint + '/subscribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: form.elements.email.value })
      })
      status.textContent = result.ok ? 'Check your inbox for a confirmation link if needed.' : 'Please check your address and try again later.'
      if (result.ok) form.reset()
    } catch {
      status.textContent = 'Couldn’t connect. Please try again.'
    } finally {
      submit.disabled = false
    }
  }
  const visited = new Set()

  function close() {
    form.hidden = true
    form.reset()
    status.textContent = ''
    panel.hidden = true
    trigger.hidden = false
    trigger.focus()
    onChange(false)
  }

  for (const [question, reply, destination] of [...topics, ['Goodbye.']]) {
    const item = document.createElement('li')
    const button = document.createElement('button')
    button.textContent = question
    button.onclick = () => {
      if (destination) return location.assign(destination)
      if (!reply) return close()
      visited.add(question)
      button.classList.add('asked')
      speech.textContent = reply
      form.hidden = question !== topics[3][0]
      if (!form.hidden) form.elements.email.focus()
    }
    item.append(button)
    choices.append(item)
  }

  trigger.onclick = () => {
    trigger.hidden = true
    panel.hidden = false
    speech.textContent = visited.size
      ? 'Welcome back! What else would you like to know?'
      : 'Ahoy! You made it to the island. What brings you to our little pier?'
    choices.querySelector('button').focus()
    onChange(true)
  }
  window.addEventListener('keydown', event => {
    if (panel.hidden || event.repeat || event.metaKey || event.ctrlKey || event.altKey) return
    if (event.key === 'Escape') return close()
    if (event.target.closest('form') && event.key !== 'Tab') return
    const buttons = [...panel.querySelectorAll('button:not(:disabled), input')].filter(el => !el.closest('[hidden]'))
    const index = buttons.indexOf(document.activeElement)
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp' || event.key === 'Tab') {
      event.preventDefault()
      const step = event.key === 'ArrowUp' || event.shiftKey ? -1 : 1
      buttons[(index + step + buttons.length) % buttons.length].focus()
    }
    if (/^[1-9]$/.test(event.key)) {
      const button = choices.querySelectorAll('button')[Number(event.key) - 1]
      if (!button) return
      button.focus()
      button.click()
    }
  })
  return trigger
}
