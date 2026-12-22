import { Component, Suspense, type ReactNode } from "react";

// Keep navigation available when a page module fails after a deployment.
// Reload only on request so a student never gets stuck in a reload loop.
export class RouteBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    if (this.state.failed)
      return (
        <section role="alert" className="panel tile m-5">
          <h2>This page couldn’t open</h2>
          <p>Check your connection and reload to get the latest version.</p>
          <button className="btn primary" onClick={() => location.reload()}>
            Reload page
          </button>
        </section>
      );
    return (
      <Suspense
        fallback={
          <p className="routeWait" role="status">
            Opening page…
          </p>
        }
      >
        {this.props.children}
      </Suspense>
    );
  }
}
