/**
 * Types for the browser "events" package (the Node EventEmitter polyfill JsSIP 3.14+ builds on). The package ships
 * no types and the dashboard does not load @types/node, so without this file every JsSIP emitter (UA, RTCSession)
 * would lose its `on`/`off` methods. Only the generic, typed-map form JsSIP declares is described.
 */
declare module "events" {
  type Listener<T, K extends keyof T> = T[K] extends unknown[] ? (...args: T[K]) => void : never;

  export class EventEmitter<T = Record<string, unknown[]>> {
    on<K extends keyof T>(event: K, listener: Listener<T, K>): this;
    once<K extends keyof T>(event: K, listener: Listener<T, K>): this;
    off<K extends keyof T>(event: K, listener: Listener<T, K>): this;
    addListener<K extends keyof T>(event: K, listener: Listener<T, K>): this;
    removeListener<K extends keyof T>(event: K, listener: Listener<T, K>): this;
    removeAllListeners(event?: keyof T): this;
    emit<K extends keyof T>(event: K, ...args: T[K] extends unknown[] ? T[K] : never): boolean;
    listenerCount(event: keyof T): number;
    setMaxListeners(n: number): this;
  }
  export default EventEmitter;
}
