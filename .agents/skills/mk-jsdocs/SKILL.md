---
description: Update all public and private interfaces, classes, and signatures with JSDocs comments explaining what a method, function , or class does and what it's parameters are for
name: mk-jsdocs
allowed-tools: Read, Grep, Glob, Edit, Bash
disable-model-invocation: true
triggers:
  - user
metadata:
  invocation: explicit-only
  slash-command: /mk-jsdocs
---

Add JSDoc comments to every interface, class, function, and method — public and private — that lacks one.

For each declaration:
- Open with a one-sentence summary of what it does or represents.
- Document each parameter with `@param` (name, purpose, notable constraints).
- Document non-void return values with `@returns`.
- Document interface and class members inline with a brief `/** */` comment.

Rules:
- Do not modify any code — comments only.
- Do not duplicate type information already expressed in TypeScript; describe intent, not types.
- Skip declarations that already have an accurate JSDoc.
- Preserve existing comments; extend rather than replace them.
- If there is an existing comment on a function, method, or class above it's signature, then add the JSDoc comment below it, not above it.
- Use clear, concise, and jargon-free language; avoid unnecessary verbosity.
- Use the present tense and active voice.
- Use the imperative mood for function/method descriptions (e.g., "Return the sum of two numbers" instead of "Returns the sum of two numbers").
- Use the third person for class/interface descriptions (e.g., "Represents a user account" instead of "This class represents a user account").
- Use the `@example` tag to provide a short code snippet demonstrating usage for any public method or function that is not self-explanatory.
- Use the `@deprecated` tag for any deprecated methods, functions, or classes, and provide guidance on what to use instead.
- Use the `@see` tag to reference related methods, functions, or classes when appropriate.
- Use the `@throws` tag to document any exceptions that a method or function may throw, including the conditions under which they are thrown.
- Use the `@async` tag for any asynchronous methods or functions.
- Use the `@private` tag for any private methods, functions, or classes that are not intended to be used outside of their defining module.
- Use the `@protected` tag for any protected methods, functions, or classes that are intended to be used only within their defining class or subclasses.
- Use the `@readonly` tag for any properties that are read-only and cannot be modified after initialization.
- Use the `@static` tag for any static methods, functions, or properties that belong to a class rather than an instance of the class.
- Use the `@abstract` tag for any abstract methods or classes that are intended to be subclassed and implemented by concrete classes.
- Use the `@interface` tag for any interfaces that define a contract for classes to implement.
- Use the `@module` tag for any modules that group related classes, functions, or constants together.
