import '@testing-library/jest-dom'

// jsdom@16 does not implement scrollIntoView
Element.prototype.scrollIntoView = () => {}
