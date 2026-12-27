import { request } from './client'

type Side = 'cover' | 'stego'

export type DetectorResult = { label: Side; cover_probability: number; stego_probability: number }

export type ShapResult = {
  explanation: string
  note: string
  /** The 3 most important regions, strongest first. */
  regions: { name: string; pushes_towards: Side; share: number }[]
  /** A PNG as base64 text. */
  heatmap: string
}

/** Ask the detector about a prepared image. */
export function checkImage(id: number): Promise<DetectorResult> {
  return request(`/api/detection/predict/${id}`, { method: 'POST', timeoutSeconds: 60 })
}

/** SHAP: which parts of the image mattered to the detector? */
export function explainImage(id: number): Promise<ShapResult> {
  return request(`/api/explain/shap/${id}`, { method: 'POST', timeoutSeconds: 60 })
}
