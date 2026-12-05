import { Component, type PropsWithChildren } from 'react';
import { messages } from '../locales/ru';

export class AppErrorBoundary extends Component<PropsWithChildren, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) {
      return <div className="tg-screen"><div className="tg-empty2" role="alert">
        <b>{messages.startupErrorTitle}</b>
        <span>{messages.startupErrorBody}</span>
        <button className="pv-btn" onClick={() => window.location.reload()}>{messages.reload}</button>
      </div></div>;
    }
    return this.props.children;
  }
}
