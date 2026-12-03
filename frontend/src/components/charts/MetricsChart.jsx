import { useEffect, useRef, useState } from 'react'
import * as d3 from 'd3'
import { formatMetric, metricLabel } from '../../lib/display.js'

const HEIGHT = 300
const MARGIN = { top: 16, right: 20, bottom: 40, left: 64 }

export default function MetricsChart({ buckets, metric, versionLabel }) {
  const wrapRef = useRef(null)
  const svgRef = useRef(null)
  // Draw at the container's real pixel width, so text stays normal size on wide screens
  // (a fixed viewBox scaled up to a wide window made the labels huge and overlapping).
  const [width, setWidth] = useState(760)

  useEffect(() => {
    if (!wrapRef.current) return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(280, Math.floor(entry.contentRect.width))))
    observer.observe(wrapRef.current)
    return () => observer.disconnect()
  }, [buckets?.length])

  useEffect(() => {
    if (!buckets?.length || !svgRef.current) return
    const svg = d3.select(svgRef.current)
    svg.selectAll('*').remove()

    const data = buckets.map((b) => ({ time: new Date(b.timestamp), mean: b.mean, count: b.count }))
    const x = d3.scaleTime()
      .domain(d3.extent(data, (d) => d.time))
      .range([MARGIN.left, width - MARGIN.right])
    const lo = d3.min(data, (d) => d.mean)
    const hi = d3.max(data, (d) => d.mean)
    const pad = hi - lo || Math.abs(hi) || 1
    const y = d3.scaleLinear()
      .domain([lo - pad * 0.1, hi + pad * 0.1])
      .nice()
      .range([HEIGHT - MARGIN.bottom, MARGIN.top])

    svg.append('g')
      .selectAll('line')
      .data(y.ticks(5))
      .join('line')
      .attr('x1', MARGIN.left)
      .attr('x2', width - MARGIN.right)
      .attr('y1', (d) => y(d))
      .attr('y2', (d) => y(d))
      .attr('stroke', '#e2e8f0')

    // About one time label per 140px so labels never overlap.
    svg.append('g')
      .attr('transform', `translate(0,${HEIGHT - MARGIN.bottom})`)
      .call(d3.axisBottom(x).ticks(Math.max(2, Math.floor(width / 140))).tickFormat(d3.timeFormat('%b %d, %-I %p')))
      .selectAll('text')
      .attr('fill', '#64748b')
      .attr('font-size', 11)

    const yFormat = ['accuracy', 'recall', 'precision', 'f1'].includes(metric) ? d3.format('.0%') : (v) => formatMetric(metric, v)
    svg.append('g')
      .attr('transform', `translate(${MARGIN.left},0)`)
      .call(d3.axisLeft(y).ticks(5).tickFormat(yFormat))
      .selectAll('text')
      .attr('fill', '#64748b')
      .attr('font-size', 11)

    const line = d3.line()
      .x((d) => x(d.time))
      .y((d) => y(d.mean))

    svg.append('path')
      .datum(data)
      .attr('fill', 'none')
      .attr('stroke', '#4f46e5')
      .attr('stroke-width', 2)
      .attr('d', line)

    svg.append('g')
      .selectAll('circle')
      .data(data)
      .join('circle')
      .attr('cx', (d) => x(d.time))
      .attr('cy', (d) => y(d.mean))
      .attr('r', 3.5)
      .attr('fill', '#4f46e5')
      .append('title')
      .text((d) => `${d.time.toLocaleString()}: ${formatMetric(metric, d.mean)} (average of ${d.count} measurements)`)
  }, [buckets, metric, width])

  if (!buckets?.length) {
    return <p data-testid="metrics-empty" className="text-sm text-slate-500">No {metricLabel(metric).toLowerCase()} data for this version yet.</p>
  }

  return (
    <div data-testid="metrics-chart" className="rounded-lg bg-white p-4 shadow-sm">
      <p className="mb-1 font-semibold">{metricLabel(metric)} over time{versionLabel ? `: ${versionLabel}` : ''}</p>
      <p className="mb-2 text-xs text-slate-500">
        {buckets.length === 1 ? 'One measurement so far. Hover the dot for details.' : 'Each dot is the average for one hour. Hover a dot for details.'}
      </p>
      <div ref={wrapRef} className="w-full min-w-0">
        {/* aria-label uses the raw metric key: the Selenium test checks it. */}
        <svg ref={svgRef} width={width} height={HEIGHT} viewBox={`0 0 ${width} ${HEIGHT}`} className="block max-w-full"
          role="img" aria-label={`${metric} over time`} />
      </div>
    </div>
  )
}
