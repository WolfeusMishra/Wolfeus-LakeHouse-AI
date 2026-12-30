// AudioScope input, Spectroscope speech and Fieldscope vision.
const mic = document.querySelector('#mic')
const captions = document.querySelector('#captions')
const voice = document.querySelector('#voice')
const mute = document.querySelector('#mute')
const camera = document.querySelector('#camera')
const preview = document.querySelector('#preview')
const permission = document.querySelector('#permission')
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition
let recording = null
let busy = false
let playback = null
let detector = null
let cameraRequest = 0
let cancelPermission = null
const replies = []

function setBusy(value = busy) {
  busy = value
  mic.disabled = busy
  field.readOnly = !!recording
  send.disabled = busy || !!recording
  web.disabled = busy
  for (const button of thread.querySelectorAll('.read')) {
    button.disabled = busy || !!recording
  }
}

function showCaption(reply) {
  const words = reply.words
  reply.line.textContent = captions.checked ? words.join('') : reply.activeWord
}

captions.onchange = () => {
  for (const reply of replies) showCaption(reply)
}

function stopSpeech() {
  const previous = playback
  playback = null
  mute.hidden = true
  if (!previous) return
  previous.cancel()
  previous.reply.activeWord = ''
  showCaption(previous.reply)
  statusLine.textContent = ''
}

function addPlayback(answer, text) {
  const reply = {text, line: answer.querySelector('p'), words: [], activeWord: ''}
  const button = document.createElement('button')
  button.className = 'read'
  button.textContent = 'Replay'
  button.onclick = () => speakReply(reply)
  answer.querySelector('div').append(button)
  replies.push(reply)
  return reply
}

function reveal(reply, word, separator = ' ') {
  reply.activeWord = word
  reply.words.push((reply.words.length ? separator : '') + word)
  showCaption(reply)
  if (thread.scrollHeight - thread.scrollTop - thread.clientHeight < 100) {
    thread.scrollTop = thread.scrollHeight
  }
}

function speakBrowser(job, finish) {
  if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) {
    finish('Browser voice unavailable. Choose Emma and select Replay.')
    return
  }
  const utterance = new SpeechSynthesisUtterance(job.reply.text)
  utterance.lang = 'en-GB'
  let last = 0
  utterance.onboundary = event => {
    if (playback !== job || event.name !== 'word' || event.charIndex < last) return
    const word = utterance.text.slice(event.charIndex).split(/\s/u)[0]
    if (!word) return
    const gap = utterance.text.slice(last, event.charIndex)
    reveal(job.reply, word, gap)
    last = event.charIndex + word.length
  }
  utterance.onend = () => finish()
  utterance.onerror = () => finish('Speech failed. Choose a different voice and select Replay.')
  job.cancel = () => speechSynthesis.cancel()
  speechSynthesis.speak(utterance)
}

async function speakReply(reply) {
  if (recording) return
  stopSpeech()
  reply.words = []
  showCaption(reply)
  const job = {reply, cancel() {}}
  playback = job
  mute.hidden = false
  function finish(message = '') {
    if (playback !== job) return
    stopSpeech()
    statusLine.textContent = message
  }
  try {
    if (voice.value === 'browser') return speakBrowser(job, finish)
    const controller = new AbortController()
    job.cancel = () => controller.abort()
    statusLine.textContent = 'Preparing ' + voice.selectedOptions[0].textContent + '…'
    const response = await fetch('/speech', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text: reply.text, voice: voice.value}),
      signal: controller.signal
    })
    const result = await response.json()
    if (playback !== job) return
    if (!response.ok) return finish(result.error)
    const player = new Audio('data:audio/wav;base64,' + result.audio)
    let frame
    let next = 0
    let until = 0
    function tick() {
      if (playback !== job) return
      while (next < result.cues.length && result.cues[next][0] <= player.currentTime) {
        const [, end, word] = result.cues[next++]
        reveal(reply, word)
        until = end
      }
      if (reply.activeWord && player.currentTime >= until) {
        reply.activeWord = ''
        showCaption(reply)
      }
      frame = requestAnimationFrame(tick)
    }
    job.cancel = () => {
      cancelAnimationFrame(frame)
      player.pause()
    }
    player.onplaying = () => {
      if (playback !== job) return
      statusLine.textContent = ''
      cancelAnimationFrame(frame)
      tick()
    }
    player.onended = () => finish()
    player.onerror = () => finish('Could not play the audio. Select Replay.')
    await player.play()
  } catch (error) {
    finish(error.name === 'NotAllowedError' ? 'Select Replay to allow audio playback.' :
      'Speech unavailable. Choose Browser voice and select Replay.')
  }
}

mute.onclick = stopSpeech
voice.onchange = stopSpeech

function finishDictation(session, error = '') {
  if (recording !== session) return
  recording = null
  clearTimeout(session.timer)
  field.value = session.committed
  mic.textContent = 'Speak'
  mic.setAttribute('aria-pressed', 'false')
  statusLine.textContent = error
  setBusy()
  field.focus()
  if (!error && session.heard) form.requestSubmit()
}

mic.onclick = () => {
  if (recording) {
    mic.disabled = true
    statusLine.textContent = 'Finishing dictation…'
    const session = recording
    clearTimeout(session.timer)
    session.timer = setTimeout(() => {
      finishDictation(session, 'Dictation timed out. Finalized words were kept.')
      session.abort()
    }, 8000)
    session.stop()
    return
  }
  if (!Recognition) {
    statusLine.textContent = 'Speech recognition is unavailable. Try Chrome or Safari.'
    return
  }
  stopSpeech()
  const session = new Recognition()
  recording = session
  session.committed = field.value
  session.heard = false
  session.lang = navigator.language || 'en-IN'
  session.continuous = false
  session.interimResults = true
  mic.textContent = 'Finish'
  mic.setAttribute('aria-pressed', 'true')
  statusLine.textContent = 'Starting AudioScope…'
  setBusy()
  session.onstart = () => {
    if (recording !== session || mic.disabled) return
    clearTimeout(session.timer)
    statusLine.textContent = 'Listening…'
  }
  session.onresult = event => {
    if (recording !== session) return
    let interim = ''
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const result = event.results[i]
      const phrase = result[0].transcript.trim()
      if (result.isFinal && phrase) {
        session.heard = true
        session.committed = [session.committed.trimEnd(), phrase].filter(Boolean).join(' ').slice(0, field.maxLength)
      } else {
        interim += ' ' + phrase
      }
    }
    field.value = (session.committed + interim).trimStart().slice(0, field.maxLength)
    if (session.committed.length >= field.maxLength && !mic.disabled) mic.click()
  }
  session.onerror = event => {
    const errors = {
      network: 'AudioScope could not reach the speech service. Try Chrome directly.',
      'not-allowed': 'Allow microphone access to dictate a message.',
      'no-speech': 'No speech detected. Select Speak to try again.'
    }
    finishDictation(session, errors[event.error] || 'Dictation stopped. Check your microphone.')
  }
  session.onend = () => finishDictation(session, session.heard ? '' : 'No speech detected. Try again.')
  session.timer = setTimeout(() => {
    finishDictation(session, 'Microphone startup timed out. Check permissions.')
    session.abort()
  }, 20000)
  try {
    session.start()
  } catch {
    finishDictation(session, 'Could not start the microphone.')
  }
}

function visualIntent(text) {
  const question = text.toLowerCase().replace(/[^a-z0-9 ]/g, ' ').replace(/\s+/g, ' ').trim()
  if (/\b(?:do not|don t|never|without) (?:use|open|show|access|turn on) (?:the |my |your )?(?:camera|video|feed|preview)\b/.test(question)) return null
  if (/\b(?:show|display|open|turn on|let me see|bring up) (?:me |us )?(?:the |my |your |a |live )*(?:camera|video feed|live feed|preview|viewfinder|what you (?:can )?see|what you re seeing|what you are seeing)\b/.test(question)) return 'preview'
  if (/\b(?:what|which|how many|can you|do you|is there|are there|describe|identify|check|look|count|tell me|see)\b/.test(question) &&
      /\b(?:camera|webcam|in (?:the|this|my|your) (?:frame|view|scene|room)|in front of (?:me|you|the camera)|around me|on my desk|behind me|i m holding|i am holding|in my hand|what you (?:can )?see|what (?:can|do) you see|(?:can|do) you see (?:me|a|an|any|the|my|this|that|people|someone|anything)|(?:can|do) you see$|(?:can|do) you see (?:right now|here)|(?:look|check) (?:at |through )?(?:this|my surroundings|the scene)|(?:describe|scan) (?:the |this )?(?:scene|room|frame)|(?:people|objects|persons|chairs|cars|dogs|cats|books|laptops|phones) (?:are there|can you see|do you see|are visible))\b/.test(question)) return 'scan'
  return null
}

function askPermission(intent) {
  permission.hidden = false
  document.querySelector('#cameraPrompt').textContent = intent === 'preview'
    ? 'May I open your camera and show the live view?'
    : 'May I use your camera for one scan? Only object labels and positions go to Lyra.'
  return new Promise(resolve => {
    function done(allowed) {
      cancelPermission = null
      permission.hidden = true
      resolve(allowed)
    }
    cancelPermission = () => done(false)
    document.querySelector('#deny').onclick = cancelPermission
    document.querySelector('#allow').onclick = () => done(true)
  })
}

function closeCamera() {
  cameraRequest++
  cancelPermission?.()
  preview.srcObject?.getTracks().forEach(track => track.stop())
  preview.srcObject = null
  camera.hidden = true
}

document.querySelector('#closeCamera').onclick = closeCamera

async function captureScene(intent) {
  if (!await askPermission(intent)) throw new Error('Camera access cancelled. Your question is still here.')
  const request = ++cameraRequest
  let stream
  let keepOpen = false
  try {
    statusLine.textContent = 'Loading Fieldscope…'
    detector ??= import('https://wolfeusmishra.github.io/Fieldscope/detector.js')
      .then(async module => ({module, model: await module.loadDetector()}))
      .catch(error => {
        detector = null
        throw error
      })
    const {module, model} = await detector
    if (request !== cameraRequest) throw new Error('Camera closed.')
    statusLine.textContent = 'Requesting camera access…'
    stream = await navigator.mediaDevices.getUserMedia({video: true, audio: false})
    if (request !== cameraRequest) throw new Error('Camera closed.')
    preview.srcObject = stream
    stream.getVideoTracks()[0].onended = () => {
      if (preview.srcObject === stream) closeCamera()
    }
    camera.hidden = intent !== 'preview'
    await preview.play()
    const scene = await module.scan(model, preview)
    if (request !== cameraRequest) throw new Error('Camera closed.')
    keepOpen = intent === 'preview'
    return scene
  } catch (error) {
    if (request !== cameraRequest) throw new Error('Camera closed.')
    if (error.name === 'NotAllowedError') throw new Error('Camera permission denied. Your question is still here.')
    throw new Error('Camera or Fieldscope unavailable. Check your connection and camera permissions.')
  } finally {
    if (!keepOpen) {
      if (preview.srcObject === stream) closeCamera()
      else stream?.getTracks().forEach(track => track.stop())
    }
  }
}

function clearInteractions() {
  stopSpeech()
  if (recording) {
    const session = recording
    finishDictation(session, 'Dictation cancelled.')
    session.abort()
  }
  closeCamera()
  replies.length = 0
}
window.addEventListener('pagehide', clearInteractions)
