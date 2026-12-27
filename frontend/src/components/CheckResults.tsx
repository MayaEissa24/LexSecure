/** The answers of the detector and SHAP on the verify page. */

import type { DetectorResult, ShapResult } from '../api/detection'
import { DETECTOR_ACCURACY } from '../config'
import { percentages } from '../percentages'
import { Bar } from './Bar'

export function DetectorBars({ result }: { result: DetectorResult }) {
  const { cover, stego } = percentages(result.stego_probability)
  return (
    <div className="detector-box">
      <p className="soft">Detector prediction on the stego image</p>
      <ul className="bars">
        <Bar name="Cover" percent={cover} color="cover" />
        <Bar name="Stego" percent={stego} color="stego" />
      </ul>
      <p className="soft">
        The detector was about {DETECTOR_ACCURACY}% correct in our tests, and guessing would give
        50%. Use this result as a hint, not as proof.
      </p>
    </div>
  )
}

export function ShapExplanation({ result }: { result: ShapResult }) {
  return (
    <>
      <div className="shap">
        <img
          className="heatmap"
          src={`data:image/png;base64,${result.heatmap}`}
          alt="Heatmap: red areas push towards Stego, blue areas towards Cover"
        />
        <div className="shap-text">
          <p className="legend">
            <span className="dot bar-stego" aria-hidden="true" /> Pushes towards Stego
          </p>
          <p className="legend">
            <span className="dot bar-cover" aria-hidden="true" /> Pushes towards Cover
          </p>
          <p className="soft">Top contributing regions</p>
          <ul className="bars">
            {result.regions.map((region) => (
              <Bar
                key={region.name}
                name={region.name}
                percent={Math.round(region.share * 100)}
                color={region.pushes_towards}
                hint={region.pushes_towards === 'stego' ? 'towards Stego' : 'towards Cover'}
              />
            ))}
          </ul>
        </div>
      </div>
      <p>{result.explanation}</p>
      <p className="notice notice-info">{result.note}</p>
    </>
  )
}
