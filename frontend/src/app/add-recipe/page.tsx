// "use client"

// import { useEffect, useMemo, useRef, useState } from "react"
// import { useRouter } from "next/navigation"
// import "./add-recipe.css"

// type Timestamp = { id: number; time: number; text: string }
// type Ingredient = { id: number; name: string; quantity: string }

// function formatTime(seconds: number) {
//   const safe = Math.max(0, Math.floor(seconds || 0))
//   return `${Math.floor(safe / 60)}:${String(safe % 60).padStart(2, "0")}`
// }

// export default function AddRecipePage() {
//   const router = useRouter()
//   const videoRef = useRef<HTMLVideoElement>(null)
//   const [videoUrl, setVideoUrl] = useState("")
//   const [s3Key, setS3Key] = useState("")
//   const [title, setTitle] = useState("Add Title")
//   const [transcribing, setTranscribing] = useState(true)
//   const [timestamps, setTimestamps] = useState<Timestamp[]>([])
//   const [steps, setSteps] = useState(["Wash and chop vegetables", "Heat oil in a pan"])
//   const [ingredients, setIngredients] = useState<Ingredient[]>([
//     { id: 1, name: "Carrots", quantity: "" },
//     { id: 2, name: "Milk", quantity: "" },
//   ])
//   const [saved, setSaved] = useState(false)
//   const [timestampText, setTimestampText] = useState("")

//   useEffect(() => {
//     const params = new URLSearchParams(window.location.search)
//     setVideoUrl(params.get("videoUrl") || "")
//     setS3Key(params.get("s3Key") || "")
//     // The UI is ready for the transcription response. Connect the existing
//     // transcription endpoint here when its route/response schema is available.
//   }, [])

//   const currentTime = () => videoRef.current?.currentTime ?? 0

//   const addTimestamp = () => {
//     const time = currentTime()
//     setTimestamps((items) => [...items, { id: Date.now(), time, text: timestampText.trim() || "Add an action or instruction" }].sort((a, b) => a.time - b.time))
//     setTimestampText("")
//   }

//   const saveRecipe = () => {
//     const recipe = { title, s3Key, timestamps, steps, ingredients }
//     try {
//       localStorage.setItem("andaaz-draft-recipe", JSON.stringify(recipe))
//       setSaved(true)
//     } catch {
//       setSaved(false)
//     }
//   }

//   const timestampHint = useMemo(() => timestamps.length ? "Video timestamps" : "Timestamps will appear here after transcription, or add one using the footer." , [timestamps.length])

//   return (
//     <main className="recipe-editor-shell">
//       <header className="recipe-editor-header">
//         <button className="back-button" onClick={() => router.push("/")} aria-label="Back to home" title="Back to home">
//           <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 12H5m7 7-7-7 7-7" /></svg>
//         </button>
//         <span className="editor-brand">Andaaz - Se</span>
//         <button className="profile-button" aria-label="Profile">
//           <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.5"/><path d="M4.5 20c.7-3.7 3.2-5.5 7.5-5.5s6.8 1.8 7.5 5.5"/></svg>
//         </button>
//       </header>

//       <section className="recipe-title-wrap">
//         <input aria-label="Recipe title" value={title} onChange={(e) => setTitle(e.target.value)} onFocus={(e) => { if (e.target.value === "Add Title") setTitle("") }} placeholder="Add Title" />
//         <span className="title-underline" />
//       </section>

//       <section className="editor-workspace">
//         <div className="video-column">
//           <div className="video-frame">
//             {videoUrl ? (
//               <video ref={videoRef} src={videoUrl} controls playsInline className="recipe-video" />
//             ) : (
//               <div className="video-empty"><span className="video-empty-icon">▶</span><p>Your uploaded cooking video will appear here.</p></div>
//             )}
//           </div>
//           <div className="video-caption-row">
//             <span>{s3Key ? `Uploaded to AWS · ${s3Key.split("/").pop()}` : "Recipe video"}</span>
//             <span>{videoRef.current ? formatTime(videoRef.current.duration || 0) : ""}</span>
//           </div>
//         </div>

//         <aside className="transcription-column">
//           <div className="transcription-heading">
//             <h2>Transcribing</h2>
//             {transcribing && <span className="loading-spinner" aria-label="Transcription in progress" />}
//           </div>
//           <h3 className="timestamps-title">Timestamps</h3>
//           <div className="timestamps-panel">
//             {timestamps.length ? timestamps.map((item) => (
//               <div className="timestamp-item" key={item.id}>
//                 <button className="timestamp-time" onClick={() => { if (videoRef.current) videoRef.current.currentTime = item.time }}>{formatTime(item.time)}</button>
//                 <input value={item.text} onChange={(e) => setTimestamps((all) => all.map((t) => t.id === item.id ? { ...t, text: e.target.value } : t))} aria-label={`Description at ${formatTime(item.time)}`} />
//               </div>
//             )) : <p className="timestamp-empty">{timestampHint}</p>}
//             {transcribing && <p className="transcription-status">Waiting for transcription results…</p>}
//           </div>
//           <label className="timestamp-entry-label" htmlFor="timestamp-description">Add a note to the current timestamp</label>
//           <input id="timestamp-description" className="timestamp-entry" value={timestampText} onChange={(e) => setTimestampText(e.target.value)} placeholder="e.g. Add the grated carrots" />
//         </aside>
//       </section>

//       <section className="recipe-content-grid">
//         <div className="steps-section">
//           <h2>Steps</h2>
//           <div className="steps-list">
//             {steps.map((step, index) => <div className="step-row" key={index}><span className="step-number">{index + 1}</span><input value={step} onChange={(e) => setSteps((all) => all.map((s, i) => i === index ? e.target.value : s))} aria-label={`Step ${index + 1}`} /></div>)}
//           </div>
//           <button className="text-add-button" onClick={() => setSteps((all) => [...all, ""])}>+ Add step</button>
//         </div>
//         <div className="ingredients-section">
//           <h2>Ingredients</h2>
//           <div className="ingredients-list">
//             {ingredients.map((ingredient) => <div className="ingredient-row" key={ingredient.id}>
//               <input value={ingredient.name} onChange={(e) => setIngredients((all) => all.map((item) => item.id === ingredient.id ? { ...item, name: e.target.value } : item))} placeholder="Ingredient" aria-label="Ingredient name" />
//               <input value={ingredient.quantity} onChange={(e) => setIngredients((all) => all.map((item) => item.id === ingredient.id ? { ...item, quantity: e.target.value } : item))} placeholder="Quantity" aria-label="Ingredient quantity" />
//             </div>)}
//           </div>
//           <button className="text-add-button" onClick={() => setIngredients((all) => [...all, { id: Date.now(), name: "", quantity: "" }])}>+ Add ingredient</button>
//         </div>
//       </section>

//       <footer className="recipe-editor-footer">
//         <button className="add-timestamp-button" onClick={addTimestamp}>＋ Add timestamp</button>
//         <div className="save-area">
//           {saved && <span className="saved-message">Saved locally</span>}
//           <button className="save-recipe-button" onClick={saveRecipe} aria-label="Save recipe" title="Save recipe">
//             <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 4.5 4.5L19 7" /></svg>
//           </button>
//         </div>
//       </footer>
//     </main>
//   )
// }

"use client"

import { useEffect, useRef, useState } from "react"
import { useRouter } from "next/navigation"
import "./add-recipe.css"

type Timestamp = {
  id: number
  time: number
  text: string
}

type Ingredient = {
  id: number
  name: string
  quantity: string
  unit: string
}

function formatTime(seconds: number) {
  const value = Math.max(0, Math.floor(seconds || 0))
  return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, "0")}`
}

export default function AddRecipePage() {
  const router = useRouter()
  const videoRef = useRef<HTMLVideoElement>(null)

  const [videoUrl, setVideoUrl] = useState("")
  const [s3Key, setS3Key] = useState("")
  const [title, setTitle] = useState("")
  const [transcript, setTranscript] = useState("")
  const [status, setStatus] = useState("waiting")
  const [currentTime, setCurrentTime] = useState(0)
  const [timestamps, setTimestamps] = useState<Timestamp[]>([])
  const [timestampText, setTimestampText] = useState("")
  const [steps, setSteps] = useState<string[]>([])
  const [ingredients, setIngredients] = useState<Ingredient[]>([])
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)

    setVideoUrl(params.get("videoUrl") || "")
    setS3Key(params.get("s3Key") || "")
    setTitle(params.get("title") || "")
    
    // Optional data supplied by the backend.
    const receivedTranscript = params.get("transcription")
    if (receivedTranscript) setTranscript(receivedTranscript)

    const receivedStatus = params.get("transcriptionStatus")
    if (receivedStatus) setStatus(receivedStatus)

    const receivedTimestamps = params.get("timestamps")
    if (receivedTimestamps) {
      try {
        setTimestamps(JSON.parse(receivedTimestamps))
      } catch {
        console.error("Invalid timestamp data")
      }
    }
  }, [])

  const addTimestamp = () => {
    const time = videoRef.current?.currentTime ?? 0

    setTimestamps(items =>
      [...items, {
        id: Date.now(),
        time,
        text: timestampText.trim() || "Add cooking instruction"
      }].sort((a, b) => a.time - b.time)
    )

    setTimestampText("")
    setSaved(false)
  }

  const updateTimestamp = (id: number, text: string) => {
    setTimestamps(items =>
      items.map(item => item.id === id ? { ...item, text } : item)
    )
    setSaved(false)
  }

  const deleteTimestamp = (id: number) => {
    setTimestamps(items => items.filter(item => item.id !== id))
    setSaved(false)
  }

  const addStep = () => {
    setSteps(items => [...items, ""])
    setSaved(false)
  }

  const updateStep = (index: number, value: string) => {
    setSteps(items => items.map((item, i) => i === index ? value : item))
    setSaved(false)
  }

  const addIngredient = () => {
    setIngredients(items => [
      ...items,
      { id: Date.now(), name: "", quantity: "", unit: "" }
    ])
    setSaved(false)
  }

  const updateIngredient = (
    id: number,
    field: keyof Ingredient,
    value: string
  ) => {
    setIngredients(items =>
      items.map(item =>
        item.id === id ? { ...item, [field]: value } : item
      )
    )
    setSaved(false)
  }

  const saveRecipe = () => {
    const recipe = {
      title,
      videoUrl,
      s3Key,
      transcript,
      timestamps,
      steps,
      ingredients
    }

    try {
      localStorage.setItem("andaaz-draft-recipe", JSON.stringify(recipe))
      setSaved(true)
    } catch {
      alert("Unable to save the draft in this browser.")
    }
  }

  return (
    <main className="recipe-editor-shell">

      {/* HEADER */}
      <header className="recipe-editor-header">
        <button
          className="back-button"
          onClick={() => router.push("/")}
          aria-label="Back"
        >
          ←
        </button>

        <span className="editor-brand">Andaaz - Se</span>

        <button className="profile-button" aria-label="Profile">
          <svg viewBox="0 0 24 24">
            <circle cx="12" cy="8" r="3.5" />
            <path d="M4.5 20c.7-3.7 3.2-5.5 7.5-5.5s6.8 1.8 7.5 5.5" />
          </svg>
        </button>
      </header>

      {/* RECIPE TITLE */}
      <section className="recipe-title-wrap">
        <input
          value={title}
          onChange={e => {
            setTitle(e.target.value)
            setSaved(false)
          }}
          placeholder="Add Title"
          aria-label="Recipe title"
        />
      </section>

      {/* VIDEO + TRANSCRIPTION */}
      <section className="editor-workspace">

        <div className="video-column">
          <div className="video-frame">
            {videoUrl ? (
              <video
                ref={videoRef}
                src={videoUrl}
                controls
                playsInline
                className="recipe-video"
                onTimeUpdate={e => setCurrentTime(e.currentTarget.currentTime)}
              />
            ) : (
              <div className="video-empty">
                <span className="video-empty-icon">▶</span>
                <p>Uploaded video will appear here</p>
                <span>No video URL received</span>
              </div>
            )}
          </div>

          <div className="video-caption-row">
            <span>{s3Key ? s3Key.split("/").pop() : "Recipe video"}</span>
            <span>{formatTime(currentTime)}</span>
          </div>
        </div>

        <aside className="transcription-column">

          <div className="transcription-heading">
            <h2>Transcription</h2>

            {status === "processing" && (
              <span className="loading-spinner" />
            )}

            {status === "completed" && (
              <span className="status-completed">✓ Completed</span>
            )}

            {status === "failed" && (
              <span className="status-failed">Failed</span>
            )}
          </div>

          <div className="transcript-panel">
            {transcript || (
              <p className="timestamp-empty">
                Transcription will appear here when received from the backend.
              </p>
            )}
          </div>

          <h3 className="timestamps-title">Timestamps</h3>

          <div className="timestamps-panel">
            {timestamps.length === 0 && (
              <p className="timestamp-empty">
                No timestamps yet. Add one using the button below.
              </p>
            )}

            {timestamps.map(item => (
              <div className="timestamp-item" key={item.id}>
                <button
                  className="timestamp-time"
                  onClick={() => {
                    if (videoRef.current) {
                      videoRef.current.currentTime = item.time
                    }
                  }}
                >
                  {formatTime(item.time)}
                </button>

                <input
                  value={item.text}
                  onChange={e => updateTimestamp(item.id, e.target.value)}
                  aria-label="Timestamp description"
                />

                <button
                  className="delete-button"
                  onClick={() => deleteTimestamp(item.id)}
                  aria-label="Delete timestamp"
                >
                  ×
                </button>
              </div>
            ))}
          </div>

          <input
            className="timestamp-entry"
            value={timestampText}
            onChange={e => setTimestampText(e.target.value)}
            placeholder="Describe cooking action..."
          />

        </aside>
      </section>

      {/* STEPS + INGREDIENTS */}
      <section className="recipe-content-grid">

        <div className="steps-section">
          <h2>Steps</h2>

          <div className="steps-list">
            {steps.map((step, index) => (
              <div className="step-row" key={index}>
                <span className="step-number">{index + 1}</span>

                <input
                  value={step}
                  onChange={e => updateStep(index, e.target.value)}
                  placeholder="Enter cooking step..."
                  aria-label={`Step ${index + 1}`}
                />

                <button
                  className="delete-button"
                  onClick={() => {
                    setSteps(items => items.filter((_, i) => i !== index))
                    setSaved(false)
                  }}
                  aria-label="Delete step"
                >
                  ×
                </button>
              </div>
            ))}
          </div>

          <button className="text-add-button" onClick={addStep}>
            + Add step
          </button>
        </div>

        <div className="ingredients-section">
          <h2>Ingredients</h2>

          <div className="ingredients-list">
            {ingredients.map(item => (
              <div className="ingredient-row" key={item.id}>
                <input
                  value={item.name}
                  onChange={e => updateIngredient(item.id, "name", e.target.value)}
                  placeholder="Ingredient"
                />

                <input
                  value={item.quantity}
                  onChange={e => updateIngredient(item.id, "quantity", e.target.value)}
                  placeholder="Quantity"
                />

                <input
                  value={item.unit}
                  onChange={e => updateIngredient(item.id, "unit", e.target.value)}
                  placeholder="Unit"
                />

                <button
                  className="delete-button"
                  onClick={() => {
                    setIngredients(items => items.filter(i => i.id !== item.id))
                    setSaved(false)
                  }}
                  aria-label="Delete ingredient"
                >
                  ×
                </button>
              </div>
            ))}
          </div>

          <button className="text-add-button" onClick={addIngredient}>
            + Add ingredient
          </button>
        </div>

      </section>

      {/* FIXED FOOTER */}
      <footer className="recipe-editor-footer">
        <button
          className="add-timestamp-button"
          onClick={addTimestamp}
        >
          + Add Timestamp · {formatTime(currentTime)}
        </button>

        <div className="save-area">
          {saved && <span className="saved-message">Draft saved</span>}

          <button
            className="save-recipe-button"
            onClick={saveRecipe}
            aria-label="Save recipe"
            title="Save recipe"
          >
            ✓
          </button>
        </div>
      </footer>

    </main>
  )
}
