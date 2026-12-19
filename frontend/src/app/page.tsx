"use client"

import { useRef, useState } from "react"
import { useRouter } from "next/navigation"

type Recipe = {
  id: number
  title: string
  description: string
  duration: string
  image: string
  favorite: boolean
}

const starterRecipes: Recipe[] = [
  {
    id: 1,
    title: "Gajar Halwa",
    description: "Rich, slow-cooked carrot pudding with nuts and a hint of cardamom.",
    duration: "30 min",
    image:
      "https://images.unsplash.com/photo-1601050690117-94f5f6fa8bd7?auto=format&fit=crop&w=1000&q=85",
    favorite: false,
  },
  {
    id: 2,
    title: "Upma",
    description: "A comforting South Indian breakfast made with roasted semolina.",
    duration: "15 min",
    image:
      "https://images.unsplash.com/photo-1626132647523-66f5bf380027?auto=format&fit=crop&w=1000&q=85",
    favorite: false,
  },
  {
    id: 3,
    title: "Poha",
    description: "Light, flavourful flattened rice tossed with spices and peanuts.",
    duration: "15 min",
    image:
      "https://images.unsplash.com/photo-1606491956689-2ea866880c84?auto=format&fit=crop&w=1000&q=85",
    favorite: false,
  },
]

function StarIcon({ filled }: { filled: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="h-[19px] w-[19px]"
      fill={filled ? "currentColor" : "none"}
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="m12 3 2.75 5.57 6.15.9-4.45 4.34 1.05 6.13L12 17.05l-5.5 2.89 1.05-6.13L3.1 9.47l6.15-.9L12 3Z" />
    </svg>
  )
}

export default function Home() {
  const [recipes, setRecipes] = useState(starterRecipes)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const router = useRouter()
  const [uploading, setUploading] = useState(false)
  const [showLogin, setShowLogin] = useState(false)
  const [uploadError, setUploadError] = useState("")
  const toggleFavorite = (id: number) => {
    setRecipes((current) =>
      current.map((recipe) =>
        recipe.id === id ? { ...recipe, favorite: !recipe.favorite } : recipe,
      ),
    )
  }


const handleRecipeUpload = async (file?: File) => {
  if (!file) return

  if (!file.type.startsWith("video/")) {
    setUploadError("Please select a video file.")
    return
  }

  setUploading(true)
  setUploadError("")

  try {
    // 1. Request AWS presigned URL
    const response = await fetch("http://localhost:8000/upload", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        filename: file.name,
        content_type: file.type || "video/mp4",
      }),
    })

    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.detail || "Could not prepare upload.")
    }

    if (!data.presigned_url || !data.s3_key) {
      throw new Error("Invalid upload response from backend.")
    }

    // 2. Upload video directly to AWS S3
    const uploadResponse = await fetch(data.presigned_url, {
      method: "PUT",
      headers: {
        "Content-Type": file.type || "video/mp4",
      },
      body: file,
    })

    if (!uploadResponse.ok) {
      throw new Error("AWS video upload failed.")
    }

    // 3. Start transcription (backend returns job_id + segments when complete)
    const transcribeResponse = await fetch("http://localhost:8000/transcribe", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        s3_key: data.s3_key,
      }),
    })

    const transcribeData = await transcribeResponse.json()
    if (!transcribeResponse.ok) {
      throw new Error(transcribeData.detail || "Transcription failed.")
    }

    // 4. Create local preview for immediate editor playback
    const videoUrl = URL.createObjectURL(file)

    // 5. Navigate to recipe editor with job_id (transcript fetched by polling)
    const params = new URLSearchParams({
      videoUrl,
      s3Key: data.s3_key,
      title: file.name.replace(/\.[^.]+$/, "").replace(/[-_]/g, " "),
      jobId: transcribeData.job_id,
    })

    router.push(`/add-recipe?${params.toString()}`)

  } catch (error) {
    setUploadError(
      error instanceof Error ? error.message : "Video upload failed."
    )
  } finally {
    setUploading(false)
  }
}

  return (
    <main className="dashboard-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Andaaz-Se home">
          Andaaz - Se
        </a>
        <div className="flex items-center gap-2">
              <button className="profile-button flex items-center gap-2 px-3 py-1 rounded border border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700 text-sm font-medium" type="button" aria-label="Profile">
                <svg className="h-5 w-5" viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M20 21v2h-2c-.5.2-1 .2-1.5 0l-2-2c-.8-.8-1.1-1.9-1.1-3.1V5c0-.6.2-1.1.5-1.5s1-.2 1.5 0l2 2c.6.6 1.1 1.3 1.5 2.1zM5 17c-1.1 0-2-.9-2-2v-2c0-.7.2-1.3.5-1.8l2-2c.3-.3.8-.5 1.3-.5s1 .2 1.3.5l2 2c.3.3.5.8.5 1.3s-.2 1-.5 1.3L5 15c-.5.5-1.1 1.1-1.8 1.8zM 9 6l2 2 2-2L9 6zm3 0l2 2 2-2L12 6zm3 0l2 2 2-2L15 6z" />
                </svg>
                Profile
              </button>
              <div className="hidden sm:block sm:flex sm:flex-col sm:w-40 sm:mt-0 sm:ml-4">
                <span className="sm:mt-0 sm:block sm:text-sm text-xs text-stone-500">Signed in as</span>
              </div>
            </div>
            <div className="sm:relative sm:inline-block">
              <div>
                <button
                  onClick={() => setShowLogin(!showLogin)}
                  className="sm:block sm:inline-flex gap-2 px-3 py-1 rounded border border-gray-300 dark:border-gray-600 hover:bg-gray-50 dark:hover:bg-gray-700 text-sm font-medium"
                  type="button"
                  aria-label="Sign in"
                >
                  <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                    <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-2 5.5c.83 0 1.5.67 1.5 1.5S6.33 9 5.5 9 4 8.33 4 7.5S5.67 5 6.5 5zm13.5 3c-.83 0-1.5.67-1.5 1.5s.67 1.5 1.5 1.5 1.5-.67 1.5-1.5-.67-1.5-1.5-1.5z" />
                  </svg>
                  Sign in
                </button>
              </div>
              {/* Login/Signup modal */}
              {showLogin && (
                <div className="fixed inset-0 bg-black/40 backdrop-blur-sm z-50 min-h-screen flex items-center justify-center p-4">
                  <div className="bg-white dark:bg-gray-800 rounded-lg p-6 w-full max-w-md transform scale-100">
                    <h2 className="text-xl font-bold text-gray-900 dark:text-gray-100 mb-4">Sign in to Andaaz-Se</h2>
                    <div className="space-y-4">
                      <div>
                        <label className="block text-sm text-gray-700 dark:text-gray-300 mb-2">Email</label>
                        <input
                          type="email"
                          placeholder="you@email.com"
                          className="w-full px-3 py-2 border rounded dark:bg-gray-700 dark:text-white"
                        />
                      </div>
                      <div>
                        <label className="block text-sm text-gray-700 dark:text-gray-300 mb-2">Password</label>
                        <input
                          type="password"
                          placeholder="••••••••"
                          className="w-full px-3 py-2 border rounded dark:bg-gray-700 dark:text-white"
                        />
                      </div>
                    </div>
                    <div className="flex justify-end space-x-3 mt-6">
                      <button
                        onClick={() => setShowLogin(false)}
                        className="px-4 py-2 border rounded text-gray-600 dark:text-gray-400 hover:text-black dark:hover:text-gray-300"
                      >
                        Cancel
                      </button>
                      <button
                        onClick={() => alert("Sign in clicked!")}
                        className="px-4 py-2 rounded bg-amber-600 text-white font-medium"
                      >
                        Sign in
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
      </header>

      <section className="upload-section" aria-labelledby="upload-heading">
        <button
          className="upload-tile"
          type="button"
          onClick={() => fileInputRef.current?.click()}
          aria-label="Choose a recipe file to upload"
        >
          <span className="plus-icon">+</span>
        </button>
        <input
          ref={fileInputRef}
          className="visually-hidden"
          type="file"
          accept="video/*,.mp4,.mov,.avi,.webm"
          onChange={(event) => {
            handleRecipeUpload(event.target.files?.[0])
            event.currentTarget.value = ""
          }}
        />
        <div className="upload-copy">
          <h1 id="upload-heading">Upload your recipe</h1>
          <p>Upload the recipe to your collection and keep your favourite dishes in one place.</p>
                    {uploading && (
            <p className="upload-status">
              Uploading video and transcribing audio... Please wait.
            </p>
          )}

          {uploadError && (
            <p className="upload-error" role="alert">
              {uploadError}
            </p>
          )}
        </div>
      </section>

      <section className="recipes-section" aria-labelledby="recipes-heading">
        <h2 id="recipes-heading" className="section-heading">Your Recipes</h2>
        <div className="recipe-grid">
          {recipes.map((recipe) => (
            <article className="recipe-card" key={recipe.id}>
              <div className="recipe-thumbnail">
                <img
                  src={recipe.image}
                  alt={recipe.title}
                  loading="lazy"
                  onError={(event) => {
                    event.currentTarget.style.opacity = "0"
                  }}
                />
                <span className="duration-badge">{recipe.duration}</span>
              </div>
              <div className="recipe-details">
                <div className="recipe-title-row">
                  <h3>{recipe.title}</h3>
                  <button
                    type="button"
                    className={`favorite-button ${recipe.favorite ? "is-favorite" : ""}`}
                    onClick={() => toggleFavorite(recipe.id)}
                    aria-label={recipe.favorite ? `Remove ${recipe.title} from favourites` : `Add ${recipe.title} to favourites`}
                    aria-pressed={recipe.favorite}
                  >
                    <StarIcon filled={recipe.favorite} />
                  </button>
                </div>
                <p className="recipe-description">{recipe.description}</p>
              </div>
            </article>
          ))}
        </div>
      </section>
    </main>
  )
}
