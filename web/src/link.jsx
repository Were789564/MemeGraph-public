import React from 'react'
import { go, href } from './nav.js'

// Real links (keyboard focus, open in new tab) that navigate without a page reload.
export function Link({ to, className, children, ...rest }) {
  return (
    <a href={href(to)} className={className} {...rest}
      onClick={(e) => { if (e.metaKey || e.ctrlKey) return; e.preventDefault(); go(to) }}>{children}</a>
  )
}
