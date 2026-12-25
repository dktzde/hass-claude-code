// Loaded into a script with --require: its clock stands still at TEST_NOW, so
// that a test run over midnight does not see two different days.
const now = Date.parse(process.env.TEST_NOW);
const RealDate = Date;
globalThis.Date = class extends RealDate {
  constructor(...args) { super(...(args.length ? args : [now])); }
  static now() { return now; }
};
