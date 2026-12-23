---
description: Update all public and private interfaces, classes, and signatures with JSDoc comments explaining what a method, function, or class does and what its parameters are for
name: mk-jsdocs
allowed-tools: Read Grep Glob Edit Bash
disable-model-invocation: true
metadata:
  invocation: explicit-only
  slash-command: /mk-jsdocs
  triggers: user
---

Add a JSDoc comment to every interface, class, function, and method that lacks one, whether public or private.

For each declaration:
- Open with a one-sentence summary of what it does or represents.
- Document each parameter with `@param`, giving its name, its purpose, and any notable constraints.
- Document non-void return values with `@returns`.
- Document interface and class members inline with a brief `/** */` comment.

Rules:
- Do not modify any code. Change comments only.
- Do not duplicate type information that TypeScript already expresses. Describe intent, not types.
- Skip declarations that already have an accurate JSDoc comment.
- Preserve existing comments. Extend them instead of replacing them.
- If a function, method, or class already has a comment above its signature, add the JSDoc comment below that comment, not above it.
- Use clear, concise language without jargon.
- Use the present tense and active voice.
- Use the imperative mood for function and method descriptions. For example, write "Return the sum of two numbers" instead of "Returns the sum of two numbers".
- Use the third person for class and interface descriptions. For example, write "Represents a user account" instead of "This class represents a user account".
- Use the `@example` tag to give a short code snippet that shows usage, for any public method or function that is not self-explanatory.
- Use the `@deprecated` tag for any deprecated method, function, or class, and say what to use instead.
- Use the `@see` tag to reference related methods, functions, or classes when appropriate.
- Use the `@throws` tag to document each exception that a method or function may throw, and the conditions under which it throws.
- Use the `@async` tag for any asynchronous method or function.
- Use the `@private` tag for any private method, function, or class that is not meant for use outside its defining module.
- Use the `@protected` tag for any protected method, function, or class that is meant for use only within its defining class or subclasses.
- Use the `@readonly` tag for any property that is read-only and cannot be modified after initialization.
- Use the `@static` tag for any static method, function, or property that belongs to a class and not to an instance of the class.
- Use the `@abstract` tag for any abstract method or class that concrete classes subclass and implement.
- Use the `@interface` tag for any interface that defines a contract for classes to implement.
- Use the `@module` tag for any module that groups related classes, functions, or constants.
