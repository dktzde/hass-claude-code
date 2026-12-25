// zod reduced to what a schema says: type, optional, description
const type = (name, values) => ({
  type: name,
  values,
  required: true,
  optional() { this.required = false; return this; },
  describe(text) { this.description = text; return this; },
});

export const z = {
  string: () => type("string"),
  number: () => type("number"),
  unknown: () => type("unknown"),
  record: () => type("record"),
  enum: (values) => type("enum", values),
};
