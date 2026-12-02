import { useEffect, useRef } from 'react'
import * as d3 from 'd3'

const WIDTH = 760
const HEIGHT = 280
const MARGIN = { top: 24, right: 16, bottom: 40, left: 56 }

export default function MetricsChart({ buckets, metric }) {
  const svgRef = useRef(null)

  useEffect(() => {
    if (!buckets?.length || !svgRef.current) return
    const svg = d3.select(svgRef.current)
    svg.selectAll('*').remove()

    const data = buckets.map((b) => ({ time: new Date(b.timestamp), mean: b.mean, count: b.count }))
    const x = d3.scaleTime()
      .domain(d3.extent(data, (d) => d.time))
      .range([MARGIN.left, WIDTH - MARGIN.right])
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
      .attr('x2', WIDTH - MARGIN.right)
      .attr('y1', (d) => y(d))
      .attr('y2', (d) => y(d))
      .attr('stroke', '#e2e8f0')

    svg.append('g')
      .attr('transform', `translate(0,${HEIGHT - MARGIN.bottom})`)
      .call(d3.axisBottom(x).ticks(6).tickFormat(d3.timeFormat('%m-%d %H:%M')))
      .selectAll('text')
      .attr('fill', '#64748b')
      .attr('font-size', 11)
      .attr('text-anchor', (_, i, nodes) => i === 0 ? 'start' : i === nodes.length - 1 ? 'end' : 'middle')

    svg.append('g')
      .attr('transform', `translate(${MARGIN.left},0)`)
      .call(d3.axisLeft(y).ticks(5))
      .selectAll('text')
      .attr('fill', '#64748b')
      .attr('font-size', 11)

    svg.append('text')
      .attr('x', MARGIN.left)
      .attr('y', 14)
      .attr('fill', '#334155')
      .attr('font-size', 12)
      .attr('font-weight', 600)
      .text(metric)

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
      .text((d) => `${d.time.toISOString()} — mean ${d.mean} (n=${d.count})`)
  }, [buckets, metric])

  if (!buckets?.length) {
    return <p data-testid="metrics-empty" className="text-sm text-slate-500">No {metric} data for this version yet.</p>
  }

  return (
    <div data-testid="metrics-chart" className="rounded-lg border border-dashed border-slate-300 bg-white p-4">
      <svg ref={svgRef} viewBox={`0 0 ${WIDTH} ${HEIGHT}`} className="w-full" role="img" aria-label={`${metric} over time`} />
    </div>
  )
}
