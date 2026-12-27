#!/usr/bin/env node
import { createRequire as __swCreateRequire } from "node:module";
const require = __swCreateRequire(import.meta.url);

var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __require = /* @__PURE__ */ ((x) => typeof require !== "undefined" ? require : typeof Proxy !== "undefined" ? new Proxy(x, {
  get: (a, b) => (typeof require !== "undefined" ? require : a)[b]
}) : x)(function(x) {
  if (typeof require !== "undefined") return require.apply(this, arguments);
  throw Error('Dynamic require of "' + x + '" is not supported');
});
var __commonJS = (cb, mod) => function __require2() {
  return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));

// node_modules/yaml/dist/nodes/identity.js
var require_identity = __commonJS({
  "node_modules/yaml/dist/nodes/identity.js"(exports) {
    "use strict";
    var ALIAS = Symbol.for("yaml.alias");
    var DOC = Symbol.for("yaml.document");
    var MAP = Symbol.for("yaml.map");
    var PAIR = Symbol.for("yaml.pair");
    var SCALAR = Symbol.for("yaml.scalar");
    var SEQ = Symbol.for("yaml.seq");
    var NODE_TYPE = Symbol.for("yaml.node.type");
    var isAlias = (node) => !!node && typeof node === "object" && node[NODE_TYPE] === ALIAS;
    var isDocument = (node) => !!node && typeof node === "object" && node[NODE_TYPE] === DOC;
    var isMap = (node) => !!node && typeof node === "object" && node[NODE_TYPE] === MAP;
    var isPair = (node) => !!node && typeof node === "object" && node[NODE_TYPE] === PAIR;
    var isScalar = (node) => !!node && typeof node === "object" && node[NODE_TYPE] === SCALAR;
    var isSeq = (node) => !!node && typeof node === "object" && node[NODE_TYPE] === SEQ;
    function isCollection(node) {
      if (node && typeof node === "object")
        switch (node[NODE_TYPE]) {
          case MAP:
          case SEQ:
            return true;
        }
      return false;
    }
    function isNode(node) {
      if (node && typeof node === "object")
        switch (node[NODE_TYPE]) {
          case ALIAS:
          case MAP:
          case SCALAR:
          case SEQ:
            return true;
        }
      return false;
    }
    var hasAnchor = (node) => (isScalar(node) || isCollection(node)) && !!node.anchor;
    exports.ALIAS = ALIAS;
    exports.DOC = DOC;
    exports.MAP = MAP;
    exports.NODE_TYPE = NODE_TYPE;
    exports.PAIR = PAIR;
    exports.SCALAR = SCALAR;
    exports.SEQ = SEQ;
    exports.hasAnchor = hasAnchor;
    exports.isAlias = isAlias;
    exports.isCollection = isCollection;
    exports.isDocument = isDocument;
    exports.isMap = isMap;
    exports.isNode = isNode;
    exports.isPair = isPair;
    exports.isScalar = isScalar;
    exports.isSeq = isSeq;
  }
});

// node_modules/yaml/dist/visit.js
var require_visit = __commonJS({
  "node_modules/yaml/dist/visit.js"(exports) {
    "use strict";
    var identity = require_identity();
    var BREAK = Symbol("break visit");
    var SKIP = Symbol("skip children");
    var REMOVE = Symbol("remove node");
    function visit(node, visitor) {
      const visitor_ = initVisitor(visitor);
      if (identity.isDocument(node)) {
        const cd = visit_(null, node.contents, visitor_, Object.freeze([node]));
        if (cd === REMOVE)
          node.contents = null;
      } else
        visit_(null, node, visitor_, Object.freeze([]));
    }
    visit.BREAK = BREAK;
    visit.SKIP = SKIP;
    visit.REMOVE = REMOVE;
    function visit_(key, node, visitor, path17) {
      const ctrl = callVisitor(key, node, visitor, path17);
      if (identity.isNode(ctrl) || identity.isPair(ctrl)) {
        replaceNode(key, path17, ctrl);
        return visit_(key, ctrl, visitor, path17);
      }
      if (typeof ctrl !== "symbol") {
        if (identity.isCollection(node)) {
          path17 = Object.freeze(path17.concat(node));
          for (let i = 0; i < node.items.length; ++i) {
            const ci = visit_(i, node.items[i], visitor, path17);
            if (typeof ci === "number")
              i = ci - 1;
            else if (ci === BREAK)
              return BREAK;
            else if (ci === REMOVE) {
              node.items.splice(i, 1);
              i -= 1;
            }
          }
        } else if (identity.isPair(node)) {
          path17 = Object.freeze(path17.concat(node));
          const ck = visit_("key", node.key, visitor, path17);
          if (ck === BREAK)
            return BREAK;
          else if (ck === REMOVE)
            node.key = null;
          const cv = visit_("value", node.value, visitor, path17);
          if (cv === BREAK)
            return BREAK;
          else if (cv === REMOVE)
            node.value = null;
        }
      }
      return ctrl;
    }
    async function visitAsync(node, visitor) {
      const visitor_ = initVisitor(visitor);
      if (identity.isDocument(node)) {
        const cd = await visitAsync_(null, node.contents, visitor_, Object.freeze([node]));
        if (cd === REMOVE)
          node.contents = null;
      } else
        await visitAsync_(null, node, visitor_, Object.freeze([]));
    }
    visitAsync.BREAK = BREAK;
    visitAsync.SKIP = SKIP;
    visitAsync.REMOVE = REMOVE;
    async function visitAsync_(key, node, visitor, path17) {
      const ctrl = await callVisitor(key, node, visitor, path17);
      if (identity.isNode(ctrl) || identity.isPair(ctrl)) {
        replaceNode(key, path17, ctrl);
        return visitAsync_(key, ctrl, visitor, path17);
      }
      if (typeof ctrl !== "symbol") {
        if (identity.isCollection(node)) {
          path17 = Object.freeze(path17.concat(node));
          for (let i = 0; i < node.items.length; ++i) {
            const ci = await visitAsync_(i, node.items[i], visitor, path17);
            if (typeof ci === "number")
              i = ci - 1;
            else if (ci === BREAK)
              return BREAK;
            else if (ci === REMOVE) {
              node.items.splice(i, 1);
              i -= 1;
            }
          }
        } else if (identity.isPair(node)) {
          path17 = Object.freeze(path17.concat(node));
          const ck = await visitAsync_("key", node.key, visitor, path17);
          if (ck === BREAK)
            return BREAK;
          else if (ck === REMOVE)
            node.key = null;
          const cv = await visitAsync_("value", node.value, visitor, path17);
          if (cv === BREAK)
            return BREAK;
          else if (cv === REMOVE)
            node.value = null;
        }
      }
      return ctrl;
    }
    function initVisitor(visitor) {
      if (typeof visitor === "object" && (visitor.Collection || visitor.Node || visitor.Value)) {
        return Object.assign({
          Alias: visitor.Node,
          Map: visitor.Node,
          Scalar: visitor.Node,
          Seq: visitor.Node
        }, visitor.Value && {
          Map: visitor.Value,
          Scalar: visitor.Value,
          Seq: visitor.Value
        }, visitor.Collection && {
          Map: visitor.Collection,
          Seq: visitor.Collection
        }, visitor);
      }
      return visitor;
    }
    function callVisitor(key, node, visitor, path17) {
      if (typeof visitor === "function")
        return visitor(key, node, path17);
      if (identity.isMap(node))
        return visitor.Map?.(key, node, path17);
      if (identity.isSeq(node))
        return visitor.Seq?.(key, node, path17);
      if (identity.isPair(node))
        return visitor.Pair?.(key, node, path17);
      if (identity.isScalar(node))
        return visitor.Scalar?.(key, node, path17);
      if (identity.isAlias(node))
        return visitor.Alias?.(key, node, path17);
      return void 0;
    }
    function replaceNode(key, path17, node) {
      const parent = path17[path17.length - 1];
      if (identity.isCollection(parent)) {
        parent.items[key] = node;
      } else if (identity.isPair(parent)) {
        if (key === "key")
          parent.key = node;
        else
          parent.value = node;
      } else if (identity.isDocument(parent)) {
        parent.contents = node;
      } else {
        const pt = identity.isAlias(parent) ? "alias" : "scalar";
        throw new Error(`Cannot replace node with ${pt} parent`);
      }
    }
    exports.visit = visit;
    exports.visitAsync = visitAsync;
  }
});

// node_modules/yaml/dist/doc/directives.js
var require_directives = __commonJS({
  "node_modules/yaml/dist/doc/directives.js"(exports) {
    "use strict";
    var identity = require_identity();
    var visit = require_visit();
    var escapeChars = {
      "!": "%21",
      ",": "%2C",
      "[": "%5B",
      "]": "%5D",
      "{": "%7B",
      "}": "%7D"
    };
    var escapeTagName = (tn) => tn.replace(/[!,[\]{}]/g, (ch) => escapeChars[ch]);
    var Directives = class _Directives {
      constructor(yaml, tags) {
        this.docStart = null;
        this.docEnd = false;
        this.yaml = Object.assign({}, _Directives.defaultYaml, yaml);
        this.tags = Object.assign({}, _Directives.defaultTags, tags);
      }
      clone() {
        const copy = new _Directives(this.yaml, this.tags);
        copy.docStart = this.docStart;
        return copy;
      }
      /**
       * During parsing, get a Directives instance for the current document and
       * update the stream state according to the current version's spec.
       */
      atDocument() {
        const res = new _Directives(this.yaml, this.tags);
        switch (this.yaml.version) {
          case "1.1":
            this.atNextDocument = true;
            break;
          case "1.2":
            this.atNextDocument = false;
            this.yaml = {
              explicit: _Directives.defaultYaml.explicit,
              version: "1.2"
            };
            this.tags = Object.assign({}, _Directives.defaultTags);
            break;
        }
        return res;
      }
      /**
       * @param onError - May be called even if the action was successful
       * @returns `true` on success
       */
      add(line, onError) {
        if (this.atNextDocument) {
          this.yaml = { explicit: _Directives.defaultYaml.explicit, version: "1.1" };
          this.tags = Object.assign({}, _Directives.defaultTags);
          this.atNextDocument = false;
        }
        const parts = line.trim().split(/[ \t]+/);
        const name = parts.shift();
        switch (name) {
          case "%TAG": {
            if (parts.length !== 2) {
              onError(0, "%TAG directive should contain exactly two parts");
              if (parts.length < 2)
                return false;
            }
            const [handle, prefix] = parts;
            this.tags[handle] = prefix;
            return true;
          }
          case "%YAML": {
            this.yaml.explicit = true;
            if (parts.length !== 1) {
              onError(0, "%YAML directive should contain exactly one part");
              return false;
            }
            const [version] = parts;
            if (version === "1.1" || version === "1.2") {
              this.yaml.version = version;
              return true;
            } else {
              const isValid = /^\d+\.\d+$/.test(version);
              onError(6, `Unsupported YAML version ${version}`, isValid);
              return false;
            }
          }
          default:
            onError(0, `Unknown directive ${name}`, true);
            return false;
        }
      }
      /**
       * Resolves a tag, matching handles to those defined in %TAG directives.
       *
       * @returns Resolved tag, which may also be the non-specific tag `'!'` or a
       *   `'!local'` tag, or `null` if unresolvable.
       */
      tagName(source, onError) {
        if (source === "!")
          return "!";
        if (source[0] !== "!") {
          onError(`Not a valid tag: ${source}`);
          return null;
        }
        if (source[1] === "<") {
          const verbatim = source.slice(2, -1);
          if (verbatim === "!" || verbatim === "!!") {
            onError(`Verbatim tags aren't resolved, so ${source} is invalid.`);
            return null;
          }
          if (source[source.length - 1] !== ">")
            onError("Verbatim tags must end with a >");
          return verbatim;
        }
        const [, handle, suffix] = source.match(/^(.*!)([^!]*)$/s);
        if (!suffix)
          onError(`The ${source} tag has no suffix`);
        const prefix = this.tags[handle];
        if (prefix) {
          try {
            return prefix + decodeURIComponent(suffix);
          } catch (error) {
            onError(String(error));
            return null;
          }
        }
        if (handle === "!")
          return source;
        onError(`Could not resolve tag: ${source}`);
        return null;
      }
      /**
       * Given a fully resolved tag, returns its printable string form,
       * taking into account current tag prefixes and defaults.
       */
      tagString(tag) {
        for (const [handle, prefix] of Object.entries(this.tags)) {
          if (tag.startsWith(prefix))
            return handle + escapeTagName(tag.substring(prefix.length));
        }
        return tag[0] === "!" ? tag : `!<${tag}>`;
      }
      toString(doc) {
        const lines = this.yaml.explicit ? [`%YAML ${this.yaml.version || "1.2"}`] : [];
        const tagEntries = Object.entries(this.tags);
        let tagNames;
        if (doc && tagEntries.length > 0 && identity.isNode(doc.contents)) {
          const tags = {};
          visit.visit(doc.contents, (_key, node) => {
            if (identity.isNode(node) && node.tag)
              tags[node.tag] = true;
          });
          tagNames = Object.keys(tags);
        } else
          tagNames = [];
        for (const [handle, prefix] of tagEntries) {
          if (handle === "!!" && prefix === "tag:yaml.org,2002:")
            continue;
          if (!doc || tagNames.some((tn) => tn.startsWith(prefix)))
            lines.push(`%TAG ${handle} ${prefix}`);
        }
        return lines.join("\n");
      }
    };
    Directives.defaultYaml = { explicit: false, version: "1.2" };
    Directives.defaultTags = { "!!": "tag:yaml.org,2002:" };
    exports.Directives = Directives;
  }
});

// node_modules/yaml/dist/doc/anchors.js
var require_anchors = __commonJS({
  "node_modules/yaml/dist/doc/anchors.js"(exports) {
    "use strict";
    var identity = require_identity();
    var visit = require_visit();
    function anchorIsValid(anchor) {
      if (/[\x00-\x19\s,[\]{}]/.test(anchor)) {
        const sa = JSON.stringify(anchor);
        const msg = `Anchor must not contain whitespace or control characters: ${sa}`;
        throw new Error(msg);
      }
      return true;
    }
    function anchorNames(root) {
      const anchors = /* @__PURE__ */ new Set();
      visit.visit(root, {
        Value(_key, node) {
          if (node.anchor)
            anchors.add(node.anchor);
        }
      });
      return anchors;
    }
    function findNewAnchor(prefix, exclude) {
      for (let i = 1; true; ++i) {
        const name = `${prefix}${i}`;
        if (!exclude.has(name))
          return name;
      }
    }
    function createNodeAnchors(doc, prefix) {
      const aliasObjects = [];
      const sourceObjects = /* @__PURE__ */ new Map();
      let prevAnchors = null;
      return {
        onAnchor: (source) => {
          aliasObjects.push(source);
          prevAnchors ?? (prevAnchors = anchorNames(doc));
          const anchor = findNewAnchor(prefix, prevAnchors);
          prevAnchors.add(anchor);
          return anchor;
        },
        /**
         * With circular references, the source node is only resolved after all
         * of its child nodes are. This is why anchors are set only after all of
         * the nodes have been created.
         */
        setAnchors: () => {
          for (const source of aliasObjects) {
            const ref = sourceObjects.get(source);
            if (typeof ref === "object" && ref.anchor && (identity.isScalar(ref.node) || identity.isCollection(ref.node))) {
              ref.node.anchor = ref.anchor;
            } else {
              const error = new Error("Failed to resolve repeated object (this should not happen)");
              error.source = source;
              throw error;
            }
          }
        },
        sourceObjects
      };
    }
    exports.anchorIsValid = anchorIsValid;
    exports.anchorNames = anchorNames;
    exports.createNodeAnchors = createNodeAnchors;
    exports.findNewAnchor = findNewAnchor;
  }
});

// node_modules/yaml/dist/doc/applyReviver.js
var require_applyReviver = __commonJS({
  "node_modules/yaml/dist/doc/applyReviver.js"(exports) {
    "use strict";
    function applyReviver(reviver, obj, key, val) {
      if (val && typeof val === "object") {
        if (Array.isArray(val)) {
          for (let i = 0, len = val.length; i < len; ++i) {
            const v0 = val[i];
            const v1 = applyReviver(reviver, val, String(i), v0);
            if (v1 === void 0)
              delete val[i];
            else if (v1 !== v0)
              val[i] = v1;
          }
        } else if (val instanceof Map) {
          for (const k of Array.from(val.keys())) {
            const v0 = val.get(k);
            const v1 = applyReviver(reviver, val, k, v0);
            if (v1 === void 0)
              val.delete(k);
            else if (v1 !== v0)
              val.set(k, v1);
          }
        } else if (val instanceof Set) {
          for (const v0 of Array.from(val)) {
            const v1 = applyReviver(reviver, val, v0, v0);
            if (v1 === void 0)
              val.delete(v0);
            else if (v1 !== v0) {
              val.delete(v0);
              val.add(v1);
            }
          }
        } else {
          for (const [k, v0] of Object.entries(val)) {
            const v1 = applyReviver(reviver, val, k, v0);
            if (v1 === void 0)
              delete val[k];
            else if (v1 !== v0)
              val[k] = v1;
          }
        }
      }
      return reviver.call(obj, key, val);
    }
    exports.applyReviver = applyReviver;
  }
});

// node_modules/yaml/dist/nodes/toJS.js
var require_toJS = __commonJS({
  "node_modules/yaml/dist/nodes/toJS.js"(exports) {
    "use strict";
    var identity = require_identity();
    function toJS(value, arg, ctx) {
      if (Array.isArray(value))
        return value.map((v, i) => toJS(v, String(i), ctx));
      if (value && typeof value.toJSON === "function") {
        if (!ctx || !identity.hasAnchor(value))
          return value.toJSON(arg, ctx);
        const data = { aliasCount: 0, count: 1, res: void 0 };
        ctx.anchors.set(value, data);
        ctx.onCreate = (res2) => {
          data.res = res2;
          delete ctx.onCreate;
        };
        const res = value.toJSON(arg, ctx);
        if (ctx.onCreate)
          ctx.onCreate(res);
        return res;
      }
      if (typeof value === "bigint" && !ctx?.keep)
        return Number(value);
      return value;
    }
    exports.toJS = toJS;
  }
});

// node_modules/yaml/dist/nodes/Node.js
var require_Node = __commonJS({
  "node_modules/yaml/dist/nodes/Node.js"(exports) {
    "use strict";
    var applyReviver = require_applyReviver();
    var identity = require_identity();
    var toJS = require_toJS();
    var NodeBase = class {
      constructor(type) {
        Object.defineProperty(this, identity.NODE_TYPE, { value: type });
      }
      /** Create a copy of this node.  */
      clone() {
        const copy = Object.create(Object.getPrototypeOf(this), Object.getOwnPropertyDescriptors(this));
        if (this.range)
          copy.range = this.range.slice();
        return copy;
      }
      /** A plain JavaScript representation of this node. */
      toJS(doc, { mapAsMap, maxAliasCount, onAnchor, reviver } = {}) {
        if (!identity.isDocument(doc))
          throw new TypeError("A document argument is required");
        const ctx = {
          anchors: /* @__PURE__ */ new Map(),
          doc,
          keep: true,
          mapAsMap: mapAsMap === true,
          mapKeyWarned: false,
          maxAliasCount: typeof maxAliasCount === "number" ? maxAliasCount : 100
        };
        const res = toJS.toJS(this, "", ctx);
        if (typeof onAnchor === "function")
          for (const { count, res: res2 } of ctx.anchors.values())
            onAnchor(res2, count);
        return typeof reviver === "function" ? applyReviver.applyReviver(reviver, { "": res }, "", res) : res;
      }
    };
    exports.NodeBase = NodeBase;
  }
});

// node_modules/yaml/dist/nodes/Alias.js
var require_Alias = __commonJS({
  "node_modules/yaml/dist/nodes/Alias.js"(exports) {
    "use strict";
    var anchors = require_anchors();
    var visit = require_visit();
    var identity = require_identity();
    var Node = require_Node();
    var toJS = require_toJS();
    var Alias = class extends Node.NodeBase {
      constructor(source) {
        super(identity.ALIAS);
        this.source = source;
        Object.defineProperty(this, "tag", {
          set() {
            throw new Error("Alias nodes cannot have tags");
          }
        });
      }
      /**
       * Resolve the value of this alias within `doc`, finding the last
       * instance of the `source` anchor before this node.
       */
      resolve(doc, ctx) {
        if (ctx?.maxAliasCount === 0)
          throw new ReferenceError("Alias resolution is disabled");
        let nodes;
        if (ctx?.aliasResolveCache) {
          nodes = ctx.aliasResolveCache;
        } else {
          nodes = [];
          visit.visit(doc, {
            Node: (_key, node) => {
              if (identity.isAlias(node) || identity.hasAnchor(node))
                nodes.push(node);
            }
          });
          if (ctx)
            ctx.aliasResolveCache = nodes;
        }
        let found = void 0;
        for (const node of nodes) {
          if (node === this)
            break;
          if (node.anchor === this.source)
            found = node;
        }
        if (found && ctx) {
          const { anchors: anchors2, doc: doc2, maxAliasCount } = ctx;
          let data = anchors2.get(found);
          if (!data) {
            toJS.toJS(found, null, ctx);
            data = anchors2.get(found);
          }
          if (data?.res === void 0) {
            const msg = "This should not happen: Alias anchor was not resolved?";
            throw new ReferenceError(msg);
          }
          if (maxAliasCount >= 0) {
            data.count += 1;
            if (data.aliasCount === 0)
              data.aliasCount = getAliasCount(doc2, found, anchors2);
            if (data.count * data.aliasCount > maxAliasCount) {
              const msg = "Excessive alias count indicates a resource exhaustion attack";
              throw new ReferenceError(msg);
            }
          }
        }
        return found;
      }
      toJSON(_arg, ctx) {
        if (!ctx)
          return { source: this.source };
        const source = this.resolve(ctx.doc, ctx);
        if (!source) {
          const msg = `Unresolved alias (the anchor must be set before the alias): ${this.source}`;
          throw new ReferenceError(msg);
        }
        return ctx.anchors.get(source).res;
      }
      toString(ctx, _onComment, _onChompKeep) {
        const src = `*${this.source}`;
        if (ctx) {
          anchors.anchorIsValid(this.source);
          if (ctx.options.verifyAliasOrder && !ctx.anchors.has(this.source)) {
            const msg = `Unresolved alias (the anchor must be set before the alias): ${this.source}`;
            throw new Error(msg);
          }
          if (ctx.implicitKey)
            return `${src} `;
        }
        return src;
      }
    };
    function getAliasCount(doc, node, anchors2) {
      if (identity.isAlias(node)) {
        const source = node.resolve(doc);
        const anchor = anchors2 && source && anchors2.get(source);
        return anchor ? anchor.count * anchor.aliasCount : 0;
      } else if (identity.isCollection(node)) {
        let count = 0;
        for (const item of node.items) {
          const c = getAliasCount(doc, item, anchors2);
          if (c > count)
            count = c;
        }
        return count;
      } else if (identity.isPair(node)) {
        const kc = getAliasCount(doc, node.key, anchors2);
        const vc = getAliasCount(doc, node.value, anchors2);
        return Math.max(kc, vc);
      }
      return 1;
    }
    exports.Alias = Alias;
  }
});

// node_modules/yaml/dist/nodes/Scalar.js
var require_Scalar = __commonJS({
  "node_modules/yaml/dist/nodes/Scalar.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Node = require_Node();
    var toJS = require_toJS();
    var isScalarValue = (value) => !value || typeof value !== "function" && typeof value !== "object";
    var Scalar = class extends Node.NodeBase {
      constructor(value) {
        super(identity.SCALAR);
        this.value = value;
      }
      toJSON(arg, ctx) {
        return ctx?.keep ? this.value : toJS.toJS(this.value, arg, ctx);
      }
      toString() {
        return String(this.value);
      }
    };
    Scalar.BLOCK_FOLDED = "BLOCK_FOLDED";
    Scalar.BLOCK_LITERAL = "BLOCK_LITERAL";
    Scalar.PLAIN = "PLAIN";
    Scalar.QUOTE_DOUBLE = "QUOTE_DOUBLE";
    Scalar.QUOTE_SINGLE = "QUOTE_SINGLE";
    exports.Scalar = Scalar;
    exports.isScalarValue = isScalarValue;
  }
});

// node_modules/yaml/dist/doc/createNode.js
var require_createNode = __commonJS({
  "node_modules/yaml/dist/doc/createNode.js"(exports) {
    "use strict";
    var Alias = require_Alias();
    var identity = require_identity();
    var Scalar = require_Scalar();
    var defaultTagPrefix = "tag:yaml.org,2002:";
    function findTagObject(value, tagName, tags) {
      if (tagName) {
        const match = tags.filter((t) => t.tag === tagName);
        const tagObj = match.find((t) => !t.format) ?? match[0];
        if (!tagObj)
          throw new Error(`Tag ${tagName} not found`);
        return tagObj;
      }
      return tags.find((t) => t.identify?.(value) && !t.format);
    }
    function createNode(value, tagName, ctx) {
      if (identity.isDocument(value))
        value = value.contents;
      if (identity.isNode(value))
        return value;
      if (identity.isPair(value)) {
        const map = ctx.schema[identity.MAP].createNode?.(ctx.schema, null, ctx);
        map.items.push(value);
        return map;
      }
      if (value instanceof String || value instanceof Number || value instanceof Boolean || typeof BigInt !== "undefined" && value instanceof BigInt) {
        value = value.valueOf();
      }
      const { aliasDuplicateObjects, onAnchor, onTagObj, schema, sourceObjects } = ctx;
      let ref = void 0;
      if (aliasDuplicateObjects && value && typeof value === "object") {
        ref = sourceObjects.get(value);
        if (ref) {
          ref.anchor ?? (ref.anchor = onAnchor(value));
          return new Alias.Alias(ref.anchor);
        } else {
          ref = { anchor: null, node: null };
          sourceObjects.set(value, ref);
        }
      }
      if (tagName?.startsWith("!!"))
        tagName = defaultTagPrefix + tagName.slice(2);
      let tagObj = findTagObject(value, tagName, schema.tags);
      if (!tagObj) {
        if (value && typeof value.toJSON === "function") {
          value = value.toJSON();
        }
        if (!value || typeof value !== "object") {
          const node2 = new Scalar.Scalar(value);
          if (ref)
            ref.node = node2;
          return node2;
        }
        tagObj = value instanceof Map ? schema[identity.MAP] : Symbol.iterator in Object(value) ? schema[identity.SEQ] : schema[identity.MAP];
      }
      if (onTagObj) {
        onTagObj(tagObj);
        delete ctx.onTagObj;
      }
      const node = tagObj?.createNode ? tagObj.createNode(ctx.schema, value, ctx) : typeof tagObj?.nodeClass?.from === "function" ? tagObj.nodeClass.from(ctx.schema, value, ctx) : new Scalar.Scalar(value);
      if (tagName)
        node.tag = tagName;
      else if (!tagObj.default)
        node.tag = tagObj.tag;
      if (ref)
        ref.node = node;
      return node;
    }
    exports.createNode = createNode;
  }
});

// node_modules/yaml/dist/nodes/Collection.js
var require_Collection = __commonJS({
  "node_modules/yaml/dist/nodes/Collection.js"(exports) {
    "use strict";
    var createNode = require_createNode();
    var identity = require_identity();
    var Node = require_Node();
    function collectionFromPath(schema, path17, value) {
      let v = value;
      for (let i = path17.length - 1; i >= 0; --i) {
        const k = path17[i];
        if (typeof k === "number" && Number.isInteger(k) && k >= 0) {
          const a = [];
          a[k] = v;
          v = a;
        } else {
          v = /* @__PURE__ */ new Map([[k, v]]);
        }
      }
      return createNode.createNode(v, void 0, {
        aliasDuplicateObjects: false,
        keepUndefined: false,
        onAnchor: () => {
          throw new Error("This should not happen, please report a bug.");
        },
        schema,
        sourceObjects: /* @__PURE__ */ new Map()
      });
    }
    var isEmptyPath = (path17) => path17 == null || typeof path17 === "object" && !!path17[Symbol.iterator]().next().done;
    var Collection = class extends Node.NodeBase {
      constructor(type, schema) {
        super(type);
        Object.defineProperty(this, "schema", {
          value: schema,
          configurable: true,
          enumerable: false,
          writable: true
        });
      }
      /**
       * Create a copy of this collection.
       *
       * @param schema - If defined, overwrites the original's schema
       */
      clone(schema) {
        const copy = Object.create(Object.getPrototypeOf(this), Object.getOwnPropertyDescriptors(this));
        if (schema)
          copy.schema = schema;
        copy.items = copy.items.map((it) => identity.isNode(it) || identity.isPair(it) ? it.clone(schema) : it);
        if (this.range)
          copy.range = this.range.slice();
        return copy;
      }
      /**
       * Adds a value to the collection. For `!!map` and `!!omap` the value must
       * be a Pair instance or a `{ key, value }` object, which may not have a key
       * that already exists in the map.
       */
      addIn(path17, value) {
        if (isEmptyPath(path17))
          this.add(value);
        else {
          const [key, ...rest] = path17;
          const node = this.get(key, true);
          if (identity.isCollection(node))
            node.addIn(rest, value);
          else if (node === void 0 && this.schema)
            this.set(key, collectionFromPath(this.schema, rest, value));
          else
            throw new Error(`Expected YAML collection at ${key}. Remaining path: ${rest}`);
        }
      }
      /**
       * Removes a value from the collection.
       * @returns `true` if the item was found and removed.
       */
      deleteIn(path17) {
        const [key, ...rest] = path17;
        if (rest.length === 0)
          return this.delete(key);
        const node = this.get(key, true);
        if (identity.isCollection(node))
          return node.deleteIn(rest);
        else
          throw new Error(`Expected YAML collection at ${key}. Remaining path: ${rest}`);
      }
      /**
       * Returns item at `key`, or `undefined` if not found. By default unwraps
       * scalar values from their surrounding node; to disable set `keepScalar` to
       * `true` (collections are always returned intact).
       */
      getIn(path17, keepScalar) {
        const [key, ...rest] = path17;
        const node = this.get(key, true);
        if (rest.length === 0)
          return !keepScalar && identity.isScalar(node) ? node.value : node;
        else
          return identity.isCollection(node) ? node.getIn(rest, keepScalar) : void 0;
      }
      hasAllNullValues(allowScalar) {
        return this.items.every((node) => {
          if (!identity.isPair(node))
            return false;
          const n = node.value;
          return n == null || allowScalar && identity.isScalar(n) && n.value == null && !n.commentBefore && !n.comment && !n.tag;
        });
      }
      /**
       * Checks if the collection includes a value with the key `key`.
       */
      hasIn(path17) {
        const [key, ...rest] = path17;
        if (rest.length === 0)
          return this.has(key);
        const node = this.get(key, true);
        return identity.isCollection(node) ? node.hasIn(rest) : false;
      }
      /**
       * Sets a value in this collection. For `!!set`, `value` needs to be a
       * boolean to add/remove the item from the set.
       */
      setIn(path17, value) {
        const [key, ...rest] = path17;
        if (rest.length === 0) {
          this.set(key, value);
        } else {
          const node = this.get(key, true);
          if (identity.isCollection(node))
            node.setIn(rest, value);
          else if (node === void 0 && this.schema)
            this.set(key, collectionFromPath(this.schema, rest, value));
          else
            throw new Error(`Expected YAML collection at ${key}. Remaining path: ${rest}`);
        }
      }
    };
    exports.Collection = Collection;
    exports.collectionFromPath = collectionFromPath;
    exports.isEmptyPath = isEmptyPath;
  }
});

// node_modules/yaml/dist/stringify/stringifyComment.js
var require_stringifyComment = __commonJS({
  "node_modules/yaml/dist/stringify/stringifyComment.js"(exports) {
    "use strict";
    var stringifyComment = (str) => str.replace(/^(?!$)(?: $)?/gm, "#");
    function indentComment(comment, indent) {
      if (/^\n+$/.test(comment))
        return comment.substring(1);
      return indent ? comment.replace(/^(?! *$)/gm, indent) : comment;
    }
    var lineComment = (str, indent, comment) => str.endsWith("\n") ? indentComment(comment, indent) : comment.includes("\n") ? "\n" + indentComment(comment, indent) : (str.endsWith(" ") ? "" : " ") + comment;
    exports.indentComment = indentComment;
    exports.lineComment = lineComment;
    exports.stringifyComment = stringifyComment;
  }
});

// node_modules/yaml/dist/stringify/foldFlowLines.js
var require_foldFlowLines = __commonJS({
  "node_modules/yaml/dist/stringify/foldFlowLines.js"(exports) {
    "use strict";
    var FOLD_FLOW = "flow";
    var FOLD_BLOCK = "block";
    var FOLD_QUOTED = "quoted";
    function foldFlowLines(text, indent, mode = "flow", { indentAtStart, lineWidth = 80, minContentWidth = 20, onFold, onOverflow } = {}) {
      if (!lineWidth || lineWidth < 0)
        return text;
      if (lineWidth < minContentWidth)
        minContentWidth = 0;
      const endStep = Math.max(1 + minContentWidth, 1 + lineWidth - indent.length);
      if (text.length <= endStep)
        return text;
      const folds = [];
      const escapedFolds = {};
      let end = lineWidth - indent.length;
      if (typeof indentAtStart === "number") {
        if (indentAtStart > lineWidth - Math.max(2, minContentWidth))
          folds.push(0);
        else
          end = lineWidth - indentAtStart;
      }
      let split = void 0;
      let prev = void 0;
      let overflow = false;
      let i = -1;
      let escStart = -1;
      let escEnd = -1;
      if (mode === FOLD_BLOCK) {
        i = consumeMoreIndentedLines(text, i, indent.length);
        if (i !== -1)
          end = i + endStep;
      }
      for (let ch; ch = text[i += 1]; ) {
        if (mode === FOLD_QUOTED && ch === "\\") {
          escStart = i;
          switch (text[i + 1]) {
            case "x":
              i += 3;
              break;
            case "u":
              i += 5;
              break;
            case "U":
              i += 9;
              break;
            default:
              i += 1;
          }
          escEnd = i;
        }
        if (ch === "\n") {
          if (mode === FOLD_BLOCK)
            i = consumeMoreIndentedLines(text, i, indent.length);
          end = i + indent.length + endStep;
          split = void 0;
        } else {
          if (ch === " " && prev && prev !== " " && prev !== "\n" && prev !== "	") {
            const next = text[i + 1];
            if (next && next !== " " && next !== "\n" && next !== "	")
              split = i;
          }
          if (i >= end) {
            if (split) {
              folds.push(split);
              end = split + endStep;
              split = void 0;
            } else if (mode === FOLD_QUOTED) {
              while (prev === " " || prev === "	") {
                prev = ch;
                ch = text[i += 1];
                overflow = true;
              }
              const j = i > escEnd + 1 ? i - 2 : escStart - 1;
              if (escapedFolds[j])
                return text;
              folds.push(j);
              escapedFolds[j] = true;
              end = j + endStep;
              split = void 0;
            } else {
              overflow = true;
            }
          }
        }
        prev = ch;
      }
      if (overflow && onOverflow)
        onOverflow();
      if (folds.length === 0)
        return text;
      if (onFold)
        onFold();
      let res = text.slice(0, folds[0]);
      for (let i2 = 0; i2 < folds.length; ++i2) {
        const fold = folds[i2];
        const end2 = folds[i2 + 1] || text.length;
        if (fold === 0)
          res = `
${indent}${text.slice(0, end2)}`;
        else {
          if (mode === FOLD_QUOTED && escapedFolds[fold])
            res += `${text[fold]}\\`;
          res += `
${indent}${text.slice(fold + 1, end2)}`;
        }
      }
      return res;
    }
    function consumeMoreIndentedLines(text, i, indent) {
      let end = i;
      let start = i + 1;
      let ch = text[start];
      while (ch === " " || ch === "	") {
        if (i < start + indent) {
          ch = text[++i];
        } else {
          do {
            ch = text[++i];
          } while (ch && ch !== "\n");
          end = i;
          start = i + 1;
          ch = text[start];
        }
      }
      return end;
    }
    exports.FOLD_BLOCK = FOLD_BLOCK;
    exports.FOLD_FLOW = FOLD_FLOW;
    exports.FOLD_QUOTED = FOLD_QUOTED;
    exports.foldFlowLines = foldFlowLines;
  }
});

// node_modules/yaml/dist/stringify/stringifyString.js
var require_stringifyString = __commonJS({
  "node_modules/yaml/dist/stringify/stringifyString.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    var foldFlowLines = require_foldFlowLines();
    var getFoldOptions = (ctx, isBlock) => ({
      indentAtStart: isBlock ? ctx.indent.length : ctx.indentAtStart,
      lineWidth: ctx.options.lineWidth,
      minContentWidth: ctx.options.minContentWidth
    });
    var containsDocumentMarker = (str) => /^(%|---|\.\.\.)/m.test(str);
    function lineLengthOverLimit(str, lineWidth, indentLength) {
      if (!lineWidth || lineWidth < 0)
        return false;
      const limit = lineWidth - indentLength;
      const strLen = str.length;
      if (strLen <= limit)
        return false;
      for (let i = 0, start = 0; i < strLen; ++i) {
        if (str[i] === "\n") {
          if (i - start > limit)
            return true;
          start = i + 1;
          if (strLen - start <= limit)
            return false;
        }
      }
      return true;
    }
    function doubleQuotedString(value, ctx) {
      const json = JSON.stringify(value);
      if (ctx.options.doubleQuotedAsJSON)
        return json;
      const { implicitKey } = ctx;
      const minMultiLineLength = ctx.options.doubleQuotedMinMultiLineLength;
      const indent = ctx.indent || (containsDocumentMarker(value) ? "  " : "");
      let str = "";
      let start = 0;
      for (let i = 0, ch = json[i]; ch; ch = json[++i]) {
        if (ch === " " && json[i + 1] === "\\" && json[i + 2] === "n") {
          str += json.slice(start, i) + "\\ ";
          i += 1;
          start = i;
          ch = "\\";
        }
        if (ch === "\\")
          switch (json[i + 1]) {
            case "u":
              {
                str += json.slice(start, i);
                const code = json.substr(i + 2, 4);
                switch (code) {
                  case "0000":
                    str += "\\0";
                    break;
                  case "0007":
                    str += "\\a";
                    break;
                  case "000b":
                    str += "\\v";
                    break;
                  case "001b":
                    str += "\\e";
                    break;
                  case "0085":
                    str += "\\N";
                    break;
                  case "00a0":
                    str += "\\_";
                    break;
                  case "2028":
                    str += "\\L";
                    break;
                  case "2029":
                    str += "\\P";
                    break;
                  default:
                    if (code.substr(0, 2) === "00")
                      str += "\\x" + code.substr(2);
                    else
                      str += json.substr(i, 6);
                }
                i += 5;
                start = i + 1;
              }
              break;
            case "n":
              if (implicitKey || json[i + 2] === '"' || json.length < minMultiLineLength) {
                i += 1;
              } else {
                str += json.slice(start, i) + "\n\n";
                while (json[i + 2] === "\\" && json[i + 3] === "n" && json[i + 4] !== '"') {
                  str += "\n";
                  i += 2;
                }
                str += indent;
                if (json[i + 2] === " ")
                  str += "\\";
                i += 1;
                start = i + 1;
              }
              break;
            default:
              i += 1;
          }
      }
      str = start ? str + json.slice(start) : json;
      return implicitKey ? str : foldFlowLines.foldFlowLines(str, indent, foldFlowLines.FOLD_QUOTED, getFoldOptions(ctx, false));
    }
    function singleQuotedString(value, ctx) {
      if (ctx.options.singleQuote === false || ctx.implicitKey && value.includes("\n") || /[ \t]\n|\n[ \t]/.test(value))
        return doubleQuotedString(value, ctx);
      const indent = ctx.indent || (containsDocumentMarker(value) ? "  " : "");
      const res = "'" + value.replace(/'/g, "''").replace(/\n+/g, `$&
${indent}`) + "'";
      return ctx.implicitKey ? res : foldFlowLines.foldFlowLines(res, indent, foldFlowLines.FOLD_FLOW, getFoldOptions(ctx, false));
    }
    function quotedString(value, ctx) {
      const { singleQuote } = ctx.options;
      let qs;
      if (singleQuote === false)
        qs = doubleQuotedString;
      else {
        const hasDouble = value.includes('"');
        const hasSingle = value.includes("'");
        if (hasDouble && !hasSingle)
          qs = singleQuotedString;
        else if (hasSingle && !hasDouble)
          qs = doubleQuotedString;
        else
          qs = singleQuote ? singleQuotedString : doubleQuotedString;
      }
      return qs(value, ctx);
    }
    var blockEndNewlines;
    try {
      blockEndNewlines = new RegExp("(^|(?<!\n))\n+(?!\n|$)", "g");
    } catch {
      blockEndNewlines = /\n+(?!\n|$)/g;
    }
    function blockString({ comment, type, value }, ctx, onComment, onChompKeep) {
      const { blockQuote, commentString, lineWidth } = ctx.options;
      if (!blockQuote || /\n[\t ]+$/.test(value)) {
        return quotedString(value, ctx);
      }
      const indent = ctx.indent || (ctx.forceBlockIndent || containsDocumentMarker(value) ? "  " : "");
      const literal = blockQuote === "literal" ? true : blockQuote === "folded" || type === Scalar.Scalar.BLOCK_FOLDED ? false : type === Scalar.Scalar.BLOCK_LITERAL ? true : !lineLengthOverLimit(value, lineWidth, indent.length);
      if (!value)
        return literal ? "|\n" : ">\n";
      let chomp;
      let endStart;
      for (endStart = value.length; endStart > 0; --endStart) {
        const ch = value[endStart - 1];
        if (ch !== "\n" && ch !== "	" && ch !== " ")
          break;
      }
      let end = value.substring(endStart);
      const endNlPos = end.indexOf("\n");
      if (endNlPos === -1) {
        chomp = "-";
      } else if (value === end || endNlPos !== end.length - 1) {
        chomp = "+";
        if (onChompKeep)
          onChompKeep();
      } else {
        chomp = "";
      }
      if (end) {
        value = value.slice(0, -end.length);
        if (end[end.length - 1] === "\n")
          end = end.slice(0, -1);
        end = end.replace(blockEndNewlines, `$&${indent}`);
      }
      let startWithSpace = false;
      let startEnd;
      let startNlPos = -1;
      for (startEnd = 0; startEnd < value.length; ++startEnd) {
        const ch = value[startEnd];
        if (ch === " ")
          startWithSpace = true;
        else if (ch === "\n")
          startNlPos = startEnd;
        else
          break;
      }
      let start = value.substring(0, startNlPos < startEnd ? startNlPos + 1 : startEnd);
      if (start) {
        value = value.substring(start.length);
        start = start.replace(/\n+/g, `$&${indent}`);
      }
      const indentSize = indent ? "2" : "1";
      let header = (startWithSpace ? indentSize : "") + chomp;
      if (comment) {
        header += " " + commentString(comment.replace(/ ?[\r\n]+/g, " "));
        if (onComment)
          onComment();
      }
      if (!literal) {
        const foldedValue = value.replace(/\n+/g, "\n$&").replace(/(?:^|\n)([\t ].*)(?:([\n\t ]*)\n(?![\n\t ]))?/g, "$1$2").replace(/\n+/g, `$&${indent}`);
        let literalFallback = false;
        const foldOptions = getFoldOptions(ctx, true);
        if (blockQuote !== "folded" && type !== Scalar.Scalar.BLOCK_FOLDED) {
          foldOptions.onOverflow = () => {
            literalFallback = true;
          };
        }
        const body = foldFlowLines.foldFlowLines(`${start}${foldedValue}${end}`, indent, foldFlowLines.FOLD_BLOCK, foldOptions);
        if (!literalFallback)
          return `>${header}
${indent}${body}`;
      }
      value = value.replace(/\n+/g, `$&${indent}`);
      return `|${header}
${indent}${start}${value}${end}`;
    }
    function plainString(item, ctx, onComment, onChompKeep) {
      const { type, value } = item;
      const { actualString, implicitKey, indent, indentStep, inFlow } = ctx;
      if (implicitKey && value.includes("\n") || inFlow && /[[\]{},]/.test(value)) {
        return quotedString(value, ctx);
      }
      if (/^[\n\t ,[\]{}#&*!|>'"%@`]|^[?-]$|^[?-][ \t]|[\n:][ \t]|[ \t]\n|[\n\t ]#|[\n\t :]$/.test(value)) {
        return implicitKey || inFlow || !value.includes("\n") ? quotedString(value, ctx) : blockString(item, ctx, onComment, onChompKeep);
      }
      if (!implicitKey && !inFlow && type !== Scalar.Scalar.PLAIN && value.includes("\n")) {
        return blockString(item, ctx, onComment, onChompKeep);
      }
      if (containsDocumentMarker(value)) {
        if (indent === "") {
          ctx.forceBlockIndent = true;
          return blockString(item, ctx, onComment, onChompKeep);
        } else if (implicitKey && indent === indentStep) {
          return quotedString(value, ctx);
        }
      }
      const str = value.replace(/\n+/g, `$&
${indent}`);
      if (actualString) {
        const test = (tag) => tag.default && tag.tag !== "tag:yaml.org,2002:str" && tag.test?.test(str);
        const { compat, tags } = ctx.doc.schema;
        if (tags.some(test) || compat?.some(test))
          return quotedString(value, ctx);
      }
      return implicitKey ? str : foldFlowLines.foldFlowLines(str, indent, foldFlowLines.FOLD_FLOW, getFoldOptions(ctx, false));
    }
    function stringifyString(item, ctx, onComment, onChompKeep) {
      const { implicitKey, inFlow } = ctx;
      const ss = typeof item.value === "string" ? item : Object.assign({}, item, { value: String(item.value) });
      let { type } = item;
      if (type !== Scalar.Scalar.QUOTE_DOUBLE) {
        if (/[\x00-\x08\x0b-\x1f\x7f-\x9f\u{D800}-\u{DFFF}]/u.test(ss.value))
          type = Scalar.Scalar.QUOTE_DOUBLE;
      }
      const _stringify = (_type) => {
        switch (_type) {
          case Scalar.Scalar.BLOCK_FOLDED:
          case Scalar.Scalar.BLOCK_LITERAL:
            return implicitKey || inFlow ? quotedString(ss.value, ctx) : blockString(ss, ctx, onComment, onChompKeep);
          case Scalar.Scalar.QUOTE_DOUBLE:
            return doubleQuotedString(ss.value, ctx);
          case Scalar.Scalar.QUOTE_SINGLE:
            return singleQuotedString(ss.value, ctx);
          case Scalar.Scalar.PLAIN:
            return plainString(ss, ctx, onComment, onChompKeep);
          default:
            return null;
        }
      };
      let res = _stringify(type);
      if (res === null) {
        const { defaultKeyType, defaultStringType } = ctx.options;
        const t = implicitKey && defaultKeyType || defaultStringType;
        res = _stringify(t);
        if (res === null)
          throw new Error(`Unsupported default string type ${t}`);
      }
      return res;
    }
    exports.stringifyString = stringifyString;
  }
});

// node_modules/yaml/dist/stringify/stringify.js
var require_stringify = __commonJS({
  "node_modules/yaml/dist/stringify/stringify.js"(exports) {
    "use strict";
    var anchors = require_anchors();
    var identity = require_identity();
    var stringifyComment = require_stringifyComment();
    var stringifyString = require_stringifyString();
    function createStringifyContext(doc, options) {
      const opt = Object.assign({
        blockQuote: true,
        commentString: stringifyComment.stringifyComment,
        defaultKeyType: null,
        defaultStringType: "PLAIN",
        directives: null,
        doubleQuotedAsJSON: false,
        doubleQuotedMinMultiLineLength: 40,
        falseStr: "false",
        flowCollectionPadding: true,
        indentSeq: true,
        lineWidth: 80,
        minContentWidth: 20,
        nullStr: "null",
        simpleKeys: false,
        singleQuote: null,
        trailingComma: false,
        trueStr: "true",
        verifyAliasOrder: true
      }, doc.schema.toStringOptions, options);
      let inFlow;
      switch (opt.collectionStyle) {
        case "block":
          inFlow = false;
          break;
        case "flow":
          inFlow = true;
          break;
        default:
          inFlow = null;
      }
      return {
        anchors: /* @__PURE__ */ new Set(),
        doc,
        flowCollectionPadding: opt.flowCollectionPadding ? " " : "",
        indent: "",
        indentStep: typeof opt.indent === "number" ? " ".repeat(opt.indent) : "  ",
        inFlow,
        options: opt
      };
    }
    function getTagObject(tags, item) {
      if (item.tag) {
        const match = tags.filter((t) => t.tag === item.tag);
        if (match.length > 0)
          return match.find((t) => t.format === item.format) ?? match[0];
      }
      let tagObj = void 0;
      let obj;
      if (identity.isScalar(item)) {
        obj = item.value;
        let match = tags.filter((t) => t.identify?.(obj));
        if (match.length > 1) {
          const testMatch = match.filter((t) => t.test);
          if (testMatch.length > 0)
            match = testMatch;
        }
        tagObj = match.find((t) => t.format === item.format) ?? match.find((t) => !t.format);
      } else {
        obj = item;
        tagObj = tags.find((t) => t.nodeClass && obj instanceof t.nodeClass);
      }
      if (!tagObj) {
        const name = obj?.constructor?.name ?? (obj === null ? "null" : typeof obj);
        throw new Error(`Tag not resolved for ${name} value`);
      }
      return tagObj;
    }
    function stringifyProps(node, tagObj, { anchors: anchors$1, doc }) {
      if (!doc.directives)
        return "";
      const props = [];
      const anchor = (identity.isScalar(node) || identity.isCollection(node)) && node.anchor;
      if (anchor && anchors.anchorIsValid(anchor)) {
        anchors$1.add(anchor);
        props.push(`&${anchor}`);
      }
      const tag = node.tag ?? (tagObj.default ? null : tagObj.tag);
      if (tag)
        props.push(doc.directives.tagString(tag));
      return props.join(" ");
    }
    function stringify(item, ctx, onComment, onChompKeep) {
      if (identity.isPair(item))
        return item.toString(ctx, onComment, onChompKeep);
      if (identity.isAlias(item)) {
        if (ctx.doc.directives)
          return item.toString(ctx);
        if (ctx.resolvedAliases?.has(item)) {
          throw new TypeError(`Cannot stringify circular structure without alias nodes`);
        } else {
          if (ctx.resolvedAliases)
            ctx.resolvedAliases.add(item);
          else
            ctx.resolvedAliases = /* @__PURE__ */ new Set([item]);
          item = item.resolve(ctx.doc);
        }
      }
      let tagObj = void 0;
      const node = identity.isNode(item) ? item : ctx.doc.createNode(item, { onTagObj: (o) => tagObj = o });
      tagObj ?? (tagObj = getTagObject(ctx.doc.schema.tags, node));
      const props = stringifyProps(node, tagObj, ctx);
      if (props.length > 0)
        ctx.indentAtStart = (ctx.indentAtStart ?? 0) + props.length + 1;
      const str = typeof tagObj.stringify === "function" ? tagObj.stringify(node, ctx, onComment, onChompKeep) : identity.isScalar(node) ? stringifyString.stringifyString(node, ctx, onComment, onChompKeep) : node.toString(ctx, onComment, onChompKeep);
      if (!props)
        return str;
      return identity.isScalar(node) || str[0] === "{" || str[0] === "[" ? `${props} ${str}` : `${props}
${ctx.indent}${str}`;
    }
    exports.createStringifyContext = createStringifyContext;
    exports.stringify = stringify;
  }
});

// node_modules/yaml/dist/stringify/stringifyPair.js
var require_stringifyPair = __commonJS({
  "node_modules/yaml/dist/stringify/stringifyPair.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Scalar = require_Scalar();
    var stringify = require_stringify();
    var stringifyComment = require_stringifyComment();
    function stringifyPair({ key, value }, ctx, onComment, onChompKeep) {
      const { allNullValues, doc, indent, indentStep, options: { commentString, indentSeq, simpleKeys } } = ctx;
      let keyComment = identity.isNode(key) && key.comment || null;
      if (simpleKeys) {
        if (keyComment) {
          throw new Error("With simple keys, key nodes cannot have comments");
        }
        if (identity.isCollection(key) || !identity.isNode(key) && typeof key === "object") {
          const msg = "With simple keys, collection cannot be used as a key value";
          throw new Error(msg);
        }
      }
      let explicitKey = !simpleKeys && (!key || keyComment && value == null && !ctx.inFlow || identity.isCollection(key) || (identity.isScalar(key) ? key.type === Scalar.Scalar.BLOCK_FOLDED || key.type === Scalar.Scalar.BLOCK_LITERAL : typeof key === "object"));
      ctx = Object.assign({}, ctx, {
        allNullValues: false,
        implicitKey: !explicitKey && (simpleKeys || !allNullValues),
        indent: indent + indentStep
      });
      let keyCommentDone = false;
      let chompKeep = false;
      let str = stringify.stringify(key, ctx, () => keyCommentDone = true, () => chompKeep = true);
      if (!explicitKey && !ctx.inFlow && str.length > 1024) {
        if (simpleKeys)
          throw new Error("With simple keys, single line scalar must not span more than 1024 characters");
        explicitKey = true;
      }
      if (ctx.inFlow) {
        if (allNullValues || value == null) {
          if (keyCommentDone && onComment)
            onComment();
          return str === "" ? "?" : explicitKey ? `? ${str}` : str;
        }
      } else if (allNullValues && !simpleKeys || value == null && explicitKey) {
        str = `? ${str}`;
        if (keyComment && !keyCommentDone) {
          str += stringifyComment.lineComment(str, ctx.indent, commentString(keyComment));
        } else if (chompKeep && onChompKeep)
          onChompKeep();
        return str;
      }
      if (keyCommentDone)
        keyComment = null;
      if (explicitKey) {
        if (keyComment)
          str += stringifyComment.lineComment(str, ctx.indent, commentString(keyComment));
        str = `? ${str}
${indent}:`;
      } else {
        str = `${str}:`;
        if (keyComment)
          str += stringifyComment.lineComment(str, ctx.indent, commentString(keyComment));
      }
      let vsb, vcb, valueComment;
      if (identity.isNode(value)) {
        vsb = !!value.spaceBefore;
        vcb = value.commentBefore;
        valueComment = value.comment;
      } else {
        vsb = false;
        vcb = null;
        valueComment = null;
        if (value && typeof value === "object")
          value = doc.createNode(value);
      }
      ctx.implicitKey = false;
      if (!explicitKey && !keyComment && identity.isScalar(value))
        ctx.indentAtStart = str.length + 1;
      chompKeep = false;
      if (!indentSeq && indentStep.length >= 2 && !ctx.inFlow && !explicitKey && identity.isSeq(value) && !value.flow && !value.tag && !value.anchor) {
        ctx.indent = ctx.indent.substring(2);
      }
      let valueCommentDone = false;
      const valueStr = stringify.stringify(value, ctx, () => valueCommentDone = true, () => chompKeep = true);
      let ws = " ";
      if (keyComment || vsb || vcb) {
        ws = vsb ? "\n" : "";
        if (vcb) {
          const cs = commentString(vcb);
          ws += `
${stringifyComment.indentComment(cs, ctx.indent)}`;
        }
        if (valueStr === "" && !ctx.inFlow) {
          if (ws === "\n" && valueComment)
            ws = "\n\n";
        } else {
          ws += `
${ctx.indent}`;
        }
      } else if (!explicitKey && identity.isCollection(value)) {
        const vs0 = valueStr[0];
        const nl0 = valueStr.indexOf("\n");
        const hasNewline = nl0 !== -1;
        const flow = ctx.inFlow ?? value.flow ?? value.items.length === 0;
        if (hasNewline || !flow) {
          let hasPropsLine = false;
          if (hasNewline && (vs0 === "&" || vs0 === "!")) {
            let sp0 = valueStr.indexOf(" ");
            if (vs0 === "&" && sp0 !== -1 && sp0 < nl0 && valueStr[sp0 + 1] === "!") {
              sp0 = valueStr.indexOf(" ", sp0 + 1);
            }
            if (sp0 === -1 || nl0 < sp0)
              hasPropsLine = true;
          }
          if (!hasPropsLine)
            ws = `
${ctx.indent}`;
        }
      } else if (valueStr === "" || valueStr[0] === "\n") {
        ws = "";
      }
      str += ws + valueStr;
      if (ctx.inFlow) {
        if (valueCommentDone && onComment)
          onComment();
      } else if (valueComment && !valueCommentDone) {
        str += stringifyComment.lineComment(str, ctx.indent, commentString(valueComment));
      } else if (chompKeep && onChompKeep) {
        onChompKeep();
      }
      return str;
    }
    exports.stringifyPair = stringifyPair;
  }
});

// node_modules/yaml/dist/log.js
var require_log = __commonJS({
  "node_modules/yaml/dist/log.js"(exports) {
    "use strict";
    var node_process = __require("process");
    function debug(logLevel, ...messages) {
      if (logLevel === "debug")
        console.log(...messages);
    }
    function warn(logLevel, warning) {
      if (logLevel === "debug" || logLevel === "warn") {
        if (typeof node_process.emitWarning === "function")
          node_process.emitWarning(warning);
        else
          console.warn(warning);
      }
    }
    exports.debug = debug;
    exports.warn = warn;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/merge.js
var require_merge = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/merge.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Scalar = require_Scalar();
    var MERGE_KEY = "<<";
    var merge = {
      identify: (value) => value === MERGE_KEY || typeof value === "symbol" && value.description === MERGE_KEY,
      default: "key",
      tag: "tag:yaml.org,2002:merge",
      test: /^<<$/,
      resolve: () => Object.assign(new Scalar.Scalar(Symbol(MERGE_KEY)), {
        addToJSMap: addMergeToJSMap
      }),
      stringify: () => MERGE_KEY
    };
    var isMergeKey = (ctx, key) => (merge.identify(key) || identity.isScalar(key) && (!key.type || key.type === Scalar.Scalar.PLAIN) && merge.identify(key.value)) && ctx?.doc.schema.tags.some((tag) => tag.tag === merge.tag && tag.default);
    function addMergeToJSMap(ctx, map, value) {
      const source = resolveAliasValue(ctx, value);
      if (identity.isSeq(source))
        for (const it of source.items)
          mergeValue(ctx, map, it);
      else if (Array.isArray(source))
        for (const it of source)
          mergeValue(ctx, map, it);
      else
        mergeValue(ctx, map, source);
    }
    function mergeValue(ctx, map, value) {
      const source = resolveAliasValue(ctx, value);
      if (!identity.isMap(source))
        throw new Error("Merge sources must be maps or map aliases");
      const srcMap = source.toJSON(null, ctx, Map);
      for (const [key, value2] of srcMap) {
        if (map instanceof Map) {
          if (!map.has(key))
            map.set(key, value2);
        } else if (map instanceof Set) {
          map.add(key);
        } else if (!Object.prototype.hasOwnProperty.call(map, key)) {
          Object.defineProperty(map, key, {
            value: value2,
            writable: true,
            enumerable: true,
            configurable: true
          });
        }
      }
      return map;
    }
    function resolveAliasValue(ctx, value) {
      return ctx && identity.isAlias(value) ? value.resolve(ctx.doc, ctx) : value;
    }
    exports.addMergeToJSMap = addMergeToJSMap;
    exports.isMergeKey = isMergeKey;
    exports.merge = merge;
  }
});

// node_modules/yaml/dist/nodes/addPairToJSMap.js
var require_addPairToJSMap = __commonJS({
  "node_modules/yaml/dist/nodes/addPairToJSMap.js"(exports) {
    "use strict";
    var log = require_log();
    var merge = require_merge();
    var stringify = require_stringify();
    var identity = require_identity();
    var toJS = require_toJS();
    function addPairToJSMap(ctx, map, { key, value }) {
      if (identity.isNode(key) && key.addToJSMap)
        key.addToJSMap(ctx, map, value);
      else if (merge.isMergeKey(ctx, key))
        merge.addMergeToJSMap(ctx, map, value);
      else {
        const jsKey = toJS.toJS(key, "", ctx);
        if (map instanceof Map) {
          map.set(jsKey, toJS.toJS(value, jsKey, ctx));
        } else if (map instanceof Set) {
          map.add(jsKey);
        } else {
          const stringKey = stringifyKey(key, jsKey, ctx);
          const jsValue = toJS.toJS(value, stringKey, ctx);
          if (stringKey in map)
            Object.defineProperty(map, stringKey, {
              value: jsValue,
              writable: true,
              enumerable: true,
              configurable: true
            });
          else
            map[stringKey] = jsValue;
        }
      }
      return map;
    }
    function stringifyKey(key, jsKey, ctx) {
      if (jsKey === null)
        return "";
      if (typeof jsKey !== "object")
        return String(jsKey);
      if (identity.isNode(key) && ctx?.doc) {
        const strCtx = stringify.createStringifyContext(ctx.doc, {});
        strCtx.anchors = /* @__PURE__ */ new Set();
        for (const node of ctx.anchors.keys())
          strCtx.anchors.add(node.anchor);
        strCtx.inFlow = true;
        strCtx.inStringifyKey = true;
        const strKey = key.toString(strCtx);
        if (!ctx.mapKeyWarned) {
          let jsonStr = JSON.stringify(strKey);
          if (jsonStr.length > 40)
            jsonStr = jsonStr.substring(0, 36) + '..."';
          log.warn(ctx.doc.options.logLevel, `Keys with collection values will be stringified due to JS Object restrictions: ${jsonStr}. Set mapAsMap: true to use object keys.`);
          ctx.mapKeyWarned = true;
        }
        return strKey;
      }
      return JSON.stringify(jsKey);
    }
    exports.addPairToJSMap = addPairToJSMap;
  }
});

// node_modules/yaml/dist/nodes/Pair.js
var require_Pair = __commonJS({
  "node_modules/yaml/dist/nodes/Pair.js"(exports) {
    "use strict";
    var createNode = require_createNode();
    var stringifyPair = require_stringifyPair();
    var addPairToJSMap = require_addPairToJSMap();
    var identity = require_identity();
    function createPair(key, value, ctx) {
      const k = createNode.createNode(key, void 0, ctx);
      const v = createNode.createNode(value, void 0, ctx);
      return new Pair(k, v);
    }
    var Pair = class _Pair {
      constructor(key, value = null) {
        Object.defineProperty(this, identity.NODE_TYPE, { value: identity.PAIR });
        this.key = key;
        this.value = value;
      }
      clone(schema) {
        let { key, value } = this;
        if (identity.isNode(key))
          key = key.clone(schema);
        if (identity.isNode(value))
          value = value.clone(schema);
        return new _Pair(key, value);
      }
      toJSON(_, ctx) {
        const pair = ctx?.mapAsMap ? /* @__PURE__ */ new Map() : {};
        return addPairToJSMap.addPairToJSMap(ctx, pair, this);
      }
      toString(ctx, onComment, onChompKeep) {
        return ctx?.doc ? stringifyPair.stringifyPair(this, ctx, onComment, onChompKeep) : JSON.stringify(this);
      }
    };
    exports.Pair = Pair;
    exports.createPair = createPair;
  }
});

// node_modules/yaml/dist/stringify/stringifyCollection.js
var require_stringifyCollection = __commonJS({
  "node_modules/yaml/dist/stringify/stringifyCollection.js"(exports) {
    "use strict";
    var identity = require_identity();
    var stringify = require_stringify();
    var stringifyComment = require_stringifyComment();
    function stringifyCollection(collection, ctx, options) {
      const flow = ctx.inFlow ?? collection.flow;
      const stringify2 = flow ? stringifyFlowCollection : stringifyBlockCollection;
      return stringify2(collection, ctx, options);
    }
    function stringifyBlockCollection({ comment, items }, ctx, { blockItemPrefix, flowChars, itemIndent, onChompKeep, onComment }) {
      const { indent, options: { commentString } } = ctx;
      const itemCtx = Object.assign({}, ctx, { indent: itemIndent, type: null });
      let chompKeep = false;
      const lines = [];
      for (let i = 0; i < items.length; ++i) {
        const item = items[i];
        let comment2 = null;
        if (identity.isNode(item)) {
          if (!chompKeep && item.spaceBefore)
            lines.push("");
          addCommentBefore(ctx, lines, item.commentBefore, chompKeep);
          if (item.comment)
            comment2 = item.comment;
        } else if (identity.isPair(item)) {
          const ik = identity.isNode(item.key) ? item.key : null;
          if (ik) {
            if (!chompKeep && ik.spaceBefore)
              lines.push("");
            addCommentBefore(ctx, lines, ik.commentBefore, chompKeep);
          }
        }
        chompKeep = false;
        let str2 = stringify.stringify(item, itemCtx, () => comment2 = null, () => chompKeep = true);
        if (comment2)
          str2 += stringifyComment.lineComment(str2, itemIndent, commentString(comment2));
        if (chompKeep && comment2)
          chompKeep = false;
        lines.push(blockItemPrefix + str2);
      }
      let str;
      if (lines.length === 0) {
        str = flowChars.start + flowChars.end;
      } else {
        str = lines[0];
        for (let i = 1; i < lines.length; ++i) {
          const line = lines[i];
          str += line ? `
${indent}${line}` : "\n";
        }
      }
      if (comment) {
        str += "\n" + stringifyComment.indentComment(commentString(comment), indent);
        if (onComment)
          onComment();
      } else if (chompKeep && onChompKeep)
        onChompKeep();
      return str;
    }
    function stringifyFlowCollection({ items }, ctx, { flowChars, itemIndent }) {
      const { indent, indentStep, flowCollectionPadding: fcPadding, options: { commentString } } = ctx;
      itemIndent += indentStep;
      const itemCtx = Object.assign({}, ctx, {
        indent: itemIndent,
        inFlow: true,
        type: null
      });
      let reqNewline = false;
      let linesAtValue = 0;
      const lines = [];
      for (let i = 0; i < items.length; ++i) {
        const item = items[i];
        let comment = null;
        if (identity.isNode(item)) {
          if (item.spaceBefore)
            lines.push("");
          addCommentBefore(ctx, lines, item.commentBefore, false);
          if (item.comment)
            comment = item.comment;
        } else if (identity.isPair(item)) {
          const ik = identity.isNode(item.key) ? item.key : null;
          if (ik) {
            if (ik.spaceBefore)
              lines.push("");
            addCommentBefore(ctx, lines, ik.commentBefore, false);
            if (ik.comment)
              reqNewline = true;
          }
          const iv = identity.isNode(item.value) ? item.value : null;
          if (iv) {
            if (iv.comment)
              comment = iv.comment;
            if (iv.commentBefore)
              reqNewline = true;
          } else if (item.value == null && ik?.comment) {
            comment = ik.comment;
          }
        }
        if (comment)
          reqNewline = true;
        let str = stringify.stringify(item, itemCtx, () => comment = null);
        reqNewline || (reqNewline = lines.length > linesAtValue || str.includes("\n"));
        if (i < items.length - 1) {
          str += ",";
        } else if (ctx.options.trailingComma) {
          if (ctx.options.lineWidth > 0) {
            reqNewline || (reqNewline = lines.reduce((sum, line) => sum + line.length + 2, 2) + (str.length + 2) > ctx.options.lineWidth);
          }
          if (reqNewline) {
            str += ",";
          }
        }
        if (comment)
          str += stringifyComment.lineComment(str, itemIndent, commentString(comment));
        lines.push(str);
        linesAtValue = lines.length;
      }
      const { start, end } = flowChars;
      if (lines.length === 0) {
        return start + end;
      } else {
        if (!reqNewline) {
          const len = lines.reduce((sum, line) => sum + line.length + 2, 2);
          reqNewline = ctx.options.lineWidth > 0 && len > ctx.options.lineWidth;
        }
        if (reqNewline) {
          let str = start;
          for (const line of lines)
            str += line ? `
${indentStep}${indent}${line}` : "\n";
          return `${str}
${indent}${end}`;
        } else {
          return `${start}${fcPadding}${lines.join(" ")}${fcPadding}${end}`;
        }
      }
    }
    function addCommentBefore({ indent, options: { commentString } }, lines, comment, chompKeep) {
      if (comment && chompKeep)
        comment = comment.replace(/^\n+/, "");
      if (comment) {
        const ic = stringifyComment.indentComment(commentString(comment), indent);
        lines.push(ic.trimStart());
      }
    }
    exports.stringifyCollection = stringifyCollection;
  }
});

// node_modules/yaml/dist/nodes/YAMLMap.js
var require_YAMLMap = __commonJS({
  "node_modules/yaml/dist/nodes/YAMLMap.js"(exports) {
    "use strict";
    var stringifyCollection = require_stringifyCollection();
    var addPairToJSMap = require_addPairToJSMap();
    var Collection = require_Collection();
    var identity = require_identity();
    var Pair = require_Pair();
    var Scalar = require_Scalar();
    function findPair(items, key) {
      const k = identity.isScalar(key) ? key.value : key;
      for (const it of items) {
        if (identity.isPair(it)) {
          if (it.key === key || it.key === k)
            return it;
          if (identity.isScalar(it.key) && it.key.value === k)
            return it;
        }
      }
      return void 0;
    }
    var YAMLMap = class extends Collection.Collection {
      static get tagName() {
        return "tag:yaml.org,2002:map";
      }
      constructor(schema) {
        super(identity.MAP, schema);
        this.items = [];
      }
      /**
       * A generic collection parsing method that can be extended
       * to other node classes that inherit from YAMLMap
       */
      static from(schema, obj, ctx) {
        const { keepUndefined, replacer } = ctx;
        const map = new this(schema);
        const add = (key, value) => {
          if (typeof replacer === "function")
            value = replacer.call(obj, key, value);
          else if (Array.isArray(replacer) && !replacer.includes(key))
            return;
          if (value !== void 0 || keepUndefined)
            map.items.push(Pair.createPair(key, value, ctx));
        };
        if (obj instanceof Map) {
          for (const [key, value] of obj)
            add(key, value);
        } else if (obj && typeof obj === "object") {
          for (const key of Object.keys(obj))
            add(key, obj[key]);
        }
        if (typeof schema.sortMapEntries === "function") {
          map.items.sort(schema.sortMapEntries);
        }
        return map;
      }
      /**
       * Adds a value to the collection.
       *
       * @param overwrite - If not set `true`, using a key that is already in the
       *   collection will throw. Otherwise, overwrites the previous value.
       */
      add(pair, overwrite) {
        let _pair;
        if (identity.isPair(pair))
          _pair = pair;
        else if (!pair || typeof pair !== "object" || !("key" in pair)) {
          _pair = new Pair.Pair(pair, pair?.value);
        } else
          _pair = new Pair.Pair(pair.key, pair.value);
        const prev = findPair(this.items, _pair.key);
        const sortEntries = this.schema?.sortMapEntries;
        if (prev) {
          if (!overwrite)
            throw new Error(`Key ${_pair.key} already set`);
          if (identity.isScalar(prev.value) && Scalar.isScalarValue(_pair.value))
            prev.value.value = _pair.value;
          else
            prev.value = _pair.value;
        } else if (sortEntries) {
          const i = this.items.findIndex((item) => sortEntries(_pair, item) < 0);
          if (i === -1)
            this.items.push(_pair);
          else
            this.items.splice(i, 0, _pair);
        } else {
          this.items.push(_pair);
        }
      }
      delete(key) {
        const it = findPair(this.items, key);
        if (!it)
          return false;
        const del = this.items.splice(this.items.indexOf(it), 1);
        return del.length > 0;
      }
      get(key, keepScalar) {
        const it = findPair(this.items, key);
        const node = it?.value;
        return (!keepScalar && identity.isScalar(node) ? node.value : node) ?? void 0;
      }
      has(key) {
        return !!findPair(this.items, key);
      }
      set(key, value) {
        this.add(new Pair.Pair(key, value), true);
      }
      /**
       * @param ctx - Conversion context, originally set in Document#toJS()
       * @param {Class} Type - If set, forces the returned collection type
       * @returns Instance of Type, Map, or Object
       */
      toJSON(_, ctx, Type) {
        const map = Type ? new Type() : ctx?.mapAsMap ? /* @__PURE__ */ new Map() : {};
        if (ctx?.onCreate)
          ctx.onCreate(map);
        for (const item of this.items)
          addPairToJSMap.addPairToJSMap(ctx, map, item);
        return map;
      }
      toString(ctx, onComment, onChompKeep) {
        if (!ctx)
          return JSON.stringify(this);
        for (const item of this.items) {
          if (!identity.isPair(item))
            throw new Error(`Map items must all be pairs; found ${JSON.stringify(item)} instead`);
        }
        if (!ctx.allNullValues && this.hasAllNullValues(false))
          ctx = Object.assign({}, ctx, { allNullValues: true });
        return stringifyCollection.stringifyCollection(this, ctx, {
          blockItemPrefix: "",
          flowChars: { start: "{", end: "}" },
          itemIndent: ctx.indent || "",
          onChompKeep,
          onComment
        });
      }
    };
    exports.YAMLMap = YAMLMap;
    exports.findPair = findPair;
  }
});

// node_modules/yaml/dist/schema/common/map.js
var require_map = __commonJS({
  "node_modules/yaml/dist/schema/common/map.js"(exports) {
    "use strict";
    var identity = require_identity();
    var YAMLMap = require_YAMLMap();
    var map = {
      collection: "map",
      default: true,
      nodeClass: YAMLMap.YAMLMap,
      tag: "tag:yaml.org,2002:map",
      resolve(map2, onError) {
        if (!identity.isMap(map2))
          onError("Expected a mapping for this tag");
        return map2;
      },
      createNode: (schema, obj, ctx) => YAMLMap.YAMLMap.from(schema, obj, ctx)
    };
    exports.map = map;
  }
});

// node_modules/yaml/dist/nodes/YAMLSeq.js
var require_YAMLSeq = __commonJS({
  "node_modules/yaml/dist/nodes/YAMLSeq.js"(exports) {
    "use strict";
    var createNode = require_createNode();
    var stringifyCollection = require_stringifyCollection();
    var Collection = require_Collection();
    var identity = require_identity();
    var Scalar = require_Scalar();
    var toJS = require_toJS();
    var YAMLSeq = class extends Collection.Collection {
      static get tagName() {
        return "tag:yaml.org,2002:seq";
      }
      constructor(schema) {
        super(identity.SEQ, schema);
        this.items = [];
      }
      add(value) {
        this.items.push(value);
      }
      /**
       * Removes a value from the collection.
       *
       * `key` must contain a representation of an integer for this to succeed.
       * It may be wrapped in a `Scalar`.
       *
       * @returns `true` if the item was found and removed.
       */
      delete(key) {
        const idx = asItemIndex(key);
        if (typeof idx !== "number")
          return false;
        const del = this.items.splice(idx, 1);
        return del.length > 0;
      }
      get(key, keepScalar) {
        const idx = asItemIndex(key);
        if (typeof idx !== "number")
          return void 0;
        const it = this.items[idx];
        return !keepScalar && identity.isScalar(it) ? it.value : it;
      }
      /**
       * Checks if the collection includes a value with the key `key`.
       *
       * `key` must contain a representation of an integer for this to succeed.
       * It may be wrapped in a `Scalar`.
       */
      has(key) {
        const idx = asItemIndex(key);
        return typeof idx === "number" && idx < this.items.length;
      }
      /**
       * Sets a value in this collection. For `!!set`, `value` needs to be a
       * boolean to add/remove the item from the set.
       *
       * If `key` does not contain a representation of an integer, this will throw.
       * It may be wrapped in a `Scalar`.
       */
      set(key, value) {
        const idx = asItemIndex(key);
        if (typeof idx !== "number")
          throw new Error(`Expected a valid index, not ${key}.`);
        const prev = this.items[idx];
        if (identity.isScalar(prev) && Scalar.isScalarValue(value))
          prev.value = value;
        else
          this.items[idx] = value;
      }
      toJSON(_, ctx) {
        const seq = [];
        if (ctx?.onCreate)
          ctx.onCreate(seq);
        let i = 0;
        for (const item of this.items)
          seq.push(toJS.toJS(item, String(i++), ctx));
        return seq;
      }
      toString(ctx, onComment, onChompKeep) {
        if (!ctx)
          return JSON.stringify(this);
        return stringifyCollection.stringifyCollection(this, ctx, {
          blockItemPrefix: "- ",
          flowChars: { start: "[", end: "]" },
          itemIndent: (ctx.indent || "") + "  ",
          onChompKeep,
          onComment
        });
      }
      static from(schema, obj, ctx) {
        const { replacer } = ctx;
        const seq = new this(schema);
        if (obj && Symbol.iterator in Object(obj)) {
          let i = 0;
          for (let it of obj) {
            if (typeof replacer === "function") {
              const key = obj instanceof Set ? it : String(i++);
              it = replacer.call(obj, key, it);
            }
            seq.items.push(createNode.createNode(it, void 0, ctx));
          }
        }
        return seq;
      }
    };
    function asItemIndex(key) {
      let idx = identity.isScalar(key) ? key.value : key;
      if (idx && typeof idx === "string")
        idx = Number(idx);
      return typeof idx === "number" && Number.isInteger(idx) && idx >= 0 ? idx : null;
    }
    exports.YAMLSeq = YAMLSeq;
  }
});

// node_modules/yaml/dist/schema/common/seq.js
var require_seq = __commonJS({
  "node_modules/yaml/dist/schema/common/seq.js"(exports) {
    "use strict";
    var identity = require_identity();
    var YAMLSeq = require_YAMLSeq();
    var seq = {
      collection: "seq",
      default: true,
      nodeClass: YAMLSeq.YAMLSeq,
      tag: "tag:yaml.org,2002:seq",
      resolve(seq2, onError) {
        if (!identity.isSeq(seq2))
          onError("Expected a sequence for this tag");
        return seq2;
      },
      createNode: (schema, obj, ctx) => YAMLSeq.YAMLSeq.from(schema, obj, ctx)
    };
    exports.seq = seq;
  }
});

// node_modules/yaml/dist/schema/common/string.js
var require_string = __commonJS({
  "node_modules/yaml/dist/schema/common/string.js"(exports) {
    "use strict";
    var stringifyString = require_stringifyString();
    var string = {
      identify: (value) => typeof value === "string",
      default: true,
      tag: "tag:yaml.org,2002:str",
      resolve: (str) => str,
      stringify(item, ctx, onComment, onChompKeep) {
        ctx = Object.assign({ actualString: true }, ctx);
        return stringifyString.stringifyString(item, ctx, onComment, onChompKeep);
      }
    };
    exports.string = string;
  }
});

// node_modules/yaml/dist/schema/common/null.js
var require_null = __commonJS({
  "node_modules/yaml/dist/schema/common/null.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    var nullTag = {
      identify: (value) => value == null,
      createNode: () => new Scalar.Scalar(null),
      default: true,
      tag: "tag:yaml.org,2002:null",
      test: /^(?:~|[Nn]ull|NULL)?$/,
      resolve: () => new Scalar.Scalar(null),
      stringify: ({ source }, ctx) => typeof source === "string" && nullTag.test.test(source) ? source : ctx.options.nullStr
    };
    exports.nullTag = nullTag;
  }
});

// node_modules/yaml/dist/schema/core/bool.js
var require_bool = __commonJS({
  "node_modules/yaml/dist/schema/core/bool.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    var boolTag = {
      identify: (value) => typeof value === "boolean",
      default: true,
      tag: "tag:yaml.org,2002:bool",
      test: /^(?:[Tt]rue|TRUE|[Ff]alse|FALSE)$/,
      resolve: (str) => new Scalar.Scalar(str[0] === "t" || str[0] === "T"),
      stringify({ source, value }, ctx) {
        if (source && boolTag.test.test(source)) {
          const sv = source[0] === "t" || source[0] === "T";
          if (value === sv)
            return source;
        }
        return value ? ctx.options.trueStr : ctx.options.falseStr;
      }
    };
    exports.boolTag = boolTag;
  }
});

// node_modules/yaml/dist/stringify/stringifyNumber.js
var require_stringifyNumber = __commonJS({
  "node_modules/yaml/dist/stringify/stringifyNumber.js"(exports) {
    "use strict";
    function stringifyNumber({ format, minFractionDigits, tag, value }) {
      if (typeof value === "bigint")
        return String(value);
      const num = typeof value === "number" ? value : Number(value);
      if (!isFinite(num))
        return isNaN(num) ? ".nan" : num < 0 ? "-.inf" : ".inf";
      let n = Object.is(value, -0) ? "-0" : JSON.stringify(value);
      if (!format && minFractionDigits && (!tag || tag === "tag:yaml.org,2002:float") && /^-?\d/.test(n) && !n.includes("e")) {
        let i = n.indexOf(".");
        if (i < 0) {
          i = n.length;
          n += ".";
        }
        let d = minFractionDigits - (n.length - i - 1);
        while (d-- > 0)
          n += "0";
      }
      return n;
    }
    exports.stringifyNumber = stringifyNumber;
  }
});

// node_modules/yaml/dist/schema/core/float.js
var require_float = __commonJS({
  "node_modules/yaml/dist/schema/core/float.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    var stringifyNumber = require_stringifyNumber();
    var floatNaN = {
      identify: (value) => typeof value === "number",
      default: true,
      tag: "tag:yaml.org,2002:float",
      test: /^(?:[-+]?\.(?:inf|Inf|INF)|\.nan|\.NaN|\.NAN)$/,
      resolve: (str) => str.slice(-3).toLowerCase() === "nan" ? NaN : str[0] === "-" ? Number.NEGATIVE_INFINITY : Number.POSITIVE_INFINITY,
      stringify: stringifyNumber.stringifyNumber
    };
    var floatExp = {
      identify: (value) => typeof value === "number",
      default: true,
      tag: "tag:yaml.org,2002:float",
      format: "EXP",
      test: /^[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)[eE][-+]?[0-9]+$/,
      resolve: (str) => parseFloat(str),
      stringify(node) {
        const num = Number(node.value);
        return isFinite(num) ? num.toExponential() : stringifyNumber.stringifyNumber(node);
      }
    };
    var float = {
      identify: (value) => typeof value === "number",
      default: true,
      tag: "tag:yaml.org,2002:float",
      test: /^[-+]?(?:\.[0-9]+|[0-9]+\.[0-9]*)$/,
      resolve(str) {
        const node = new Scalar.Scalar(parseFloat(str));
        const dot = str.indexOf(".");
        if (dot !== -1 && str[str.length - 1] === "0")
          node.minFractionDigits = str.length - dot - 1;
        return node;
      },
      stringify: stringifyNumber.stringifyNumber
    };
    exports.float = float;
    exports.floatExp = floatExp;
    exports.floatNaN = floatNaN;
  }
});

// node_modules/yaml/dist/schema/core/int.js
var require_int = __commonJS({
  "node_modules/yaml/dist/schema/core/int.js"(exports) {
    "use strict";
    var stringifyNumber = require_stringifyNumber();
    var intIdentify = (value) => typeof value === "bigint" || Number.isInteger(value);
    var intResolve = (str, offset, radix, { intAsBigInt }) => intAsBigInt ? BigInt(str) : parseInt(str.substring(offset), radix);
    function intStringify(node, radix, prefix) {
      const { value } = node;
      if (intIdentify(value) && value >= 0)
        return prefix + value.toString(radix);
      return stringifyNumber.stringifyNumber(node);
    }
    var intOct = {
      identify: (value) => intIdentify(value) && value >= 0,
      default: true,
      tag: "tag:yaml.org,2002:int",
      format: "OCT",
      test: /^0o[0-7]+$/,
      resolve: (str, _onError, opt) => intResolve(str, 2, 8, opt),
      stringify: (node) => intStringify(node, 8, "0o")
    };
    var int = {
      identify: intIdentify,
      default: true,
      tag: "tag:yaml.org,2002:int",
      test: /^[-+]?[0-9]+$/,
      resolve: (str, _onError, opt) => intResolve(str, 0, 10, opt),
      stringify: stringifyNumber.stringifyNumber
    };
    var intHex = {
      identify: (value) => intIdentify(value) && value >= 0,
      default: true,
      tag: "tag:yaml.org,2002:int",
      format: "HEX",
      test: /^0x[0-9a-fA-F]+$/,
      resolve: (str, _onError, opt) => intResolve(str, 2, 16, opt),
      stringify: (node) => intStringify(node, 16, "0x")
    };
    exports.int = int;
    exports.intHex = intHex;
    exports.intOct = intOct;
  }
});

// node_modules/yaml/dist/schema/core/schema.js
var require_schema = __commonJS({
  "node_modules/yaml/dist/schema/core/schema.js"(exports) {
    "use strict";
    var map = require_map();
    var _null = require_null();
    var seq = require_seq();
    var string = require_string();
    var bool = require_bool();
    var float = require_float();
    var int = require_int();
    var schema = [
      map.map,
      seq.seq,
      string.string,
      _null.nullTag,
      bool.boolTag,
      int.intOct,
      int.int,
      int.intHex,
      float.floatNaN,
      float.floatExp,
      float.float
    ];
    exports.schema = schema;
  }
});

// node_modules/yaml/dist/schema/json/schema.js
var require_schema2 = __commonJS({
  "node_modules/yaml/dist/schema/json/schema.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    var map = require_map();
    var seq = require_seq();
    function intIdentify(value) {
      return typeof value === "bigint" || Number.isInteger(value);
    }
    var stringifyJSON = ({ value }) => JSON.stringify(value);
    var jsonScalars = [
      {
        identify: (value) => typeof value === "string",
        default: true,
        tag: "tag:yaml.org,2002:str",
        resolve: (str) => str,
        stringify: stringifyJSON
      },
      {
        identify: (value) => value == null,
        createNode: () => new Scalar.Scalar(null),
        default: true,
        tag: "tag:yaml.org,2002:null",
        test: /^null$/,
        resolve: () => null,
        stringify: stringifyJSON
      },
      {
        identify: (value) => typeof value === "boolean",
        default: true,
        tag: "tag:yaml.org,2002:bool",
        test: /^true$|^false$/,
        resolve: (str) => str === "true",
        stringify: stringifyJSON
      },
      {
        identify: intIdentify,
        default: true,
        tag: "tag:yaml.org,2002:int",
        test: /^-?(?:0|[1-9][0-9]*)$/,
        resolve: (str, _onError, { intAsBigInt }) => intAsBigInt ? BigInt(str) : parseInt(str, 10),
        stringify: ({ value }) => intIdentify(value) ? value.toString() : JSON.stringify(value)
      },
      {
        identify: (value) => typeof value === "number",
        default: true,
        tag: "tag:yaml.org,2002:float",
        test: /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]*)?(?:[eE][-+]?[0-9]+)?$/,
        resolve: (str) => parseFloat(str),
        stringify: stringifyJSON
      }
    ];
    var jsonError = {
      default: true,
      tag: "",
      test: /^/,
      resolve(str, onError) {
        onError(`Unresolved plain scalar ${JSON.stringify(str)}`);
        return str;
      }
    };
    var schema = [map.map, seq.seq].concat(jsonScalars, jsonError);
    exports.schema = schema;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/binary.js
var require_binary = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/binary.js"(exports) {
    "use strict";
    var node_buffer = __require("buffer");
    var Scalar = require_Scalar();
    var stringifyString = require_stringifyString();
    var binary = {
      identify: (value) => value instanceof Uint8Array,
      // Buffer inherits from Uint8Array
      default: false,
      tag: "tag:yaml.org,2002:binary",
      /**
       * Returns a Buffer in node and an Uint8Array in browsers
       *
       * To use the resulting buffer as an image, you'll want to do something like:
       *
       *   const blob = new Blob([buffer], { type: 'image/jpeg' })
       *   document.querySelector('#photo').src = URL.createObjectURL(blob)
       */
      resolve(src, onError) {
        if (typeof node_buffer.Buffer === "function") {
          return node_buffer.Buffer.from(src, "base64");
        } else if (typeof atob === "function") {
          const str = atob(src.replace(/[\n\r]/g, ""));
          const buffer = new Uint8Array(str.length);
          for (let i = 0; i < str.length; ++i)
            buffer[i] = str.charCodeAt(i);
          return buffer;
        } else {
          onError("This environment does not support reading binary tags; either Buffer or atob is required");
          return src;
        }
      },
      stringify({ comment, type, value }, ctx, onComment, onChompKeep) {
        if (!value)
          return "";
        const buf = value;
        let str;
        if (typeof node_buffer.Buffer === "function") {
          str = buf instanceof node_buffer.Buffer ? buf.toString("base64") : node_buffer.Buffer.from(buf.buffer).toString("base64");
        } else if (typeof btoa === "function") {
          let s = "";
          for (let i = 0; i < buf.length; ++i)
            s += String.fromCharCode(buf[i]);
          str = btoa(s);
        } else {
          throw new Error("This environment does not support writing binary tags; either Buffer or btoa is required");
        }
        type ?? (type = Scalar.Scalar.BLOCK_LITERAL);
        if (type !== Scalar.Scalar.QUOTE_DOUBLE) {
          const lineWidth = Math.max(ctx.options.lineWidth - ctx.indent.length, ctx.options.minContentWidth);
          const n = Math.ceil(str.length / lineWidth);
          const lines = new Array(n);
          for (let i = 0, o = 0; i < n; ++i, o += lineWidth) {
            lines[i] = str.substr(o, lineWidth);
          }
          str = lines.join(type === Scalar.Scalar.BLOCK_LITERAL ? "\n" : " ");
        }
        return stringifyString.stringifyString({ comment, type, value: str }, ctx, onComment, onChompKeep);
      }
    };
    exports.binary = binary;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/pairs.js
var require_pairs = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/pairs.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Pair = require_Pair();
    var Scalar = require_Scalar();
    var YAMLSeq = require_YAMLSeq();
    function resolvePairs(seq, onError) {
      if (identity.isSeq(seq)) {
        for (let i = 0; i < seq.items.length; ++i) {
          let item = seq.items[i];
          if (identity.isPair(item))
            continue;
          else if (identity.isMap(item)) {
            if (item.items.length > 1)
              onError("Each pair must have its own sequence indicator");
            const pair = item.items[0] || new Pair.Pair(new Scalar.Scalar(null));
            if (item.commentBefore)
              pair.key.commentBefore = pair.key.commentBefore ? `${item.commentBefore}
${pair.key.commentBefore}` : item.commentBefore;
            if (item.comment) {
              const cn = pair.value ?? pair.key;
              cn.comment = cn.comment ? `${item.comment}
${cn.comment}` : item.comment;
            }
            item = pair;
          }
          seq.items[i] = identity.isPair(item) ? item : new Pair.Pair(item);
        }
      } else
        onError("Expected a sequence for this tag");
      return seq;
    }
    function createPairs(schema, iterable, ctx) {
      const { replacer } = ctx;
      const pairs2 = new YAMLSeq.YAMLSeq(schema);
      pairs2.tag = "tag:yaml.org,2002:pairs";
      let i = 0;
      if (iterable && Symbol.iterator in Object(iterable))
        for (let it of iterable) {
          if (typeof replacer === "function")
            it = replacer.call(iterable, String(i++), it);
          let key, value;
          if (Array.isArray(it)) {
            if (it.length === 2) {
              key = it[0];
              value = it[1];
            } else
              throw new TypeError(`Expected [key, value] tuple: ${it}`);
          } else if (it && it instanceof Object) {
            const keys = Object.keys(it);
            if (keys.length === 1) {
              key = keys[0];
              value = it[key];
            } else {
              throw new TypeError(`Expected tuple with one key, not ${keys.length} keys`);
            }
          } else {
            key = it;
          }
          pairs2.items.push(Pair.createPair(key, value, ctx));
        }
      return pairs2;
    }
    var pairs = {
      collection: "seq",
      default: false,
      tag: "tag:yaml.org,2002:pairs",
      resolve: resolvePairs,
      createNode: createPairs
    };
    exports.createPairs = createPairs;
    exports.pairs = pairs;
    exports.resolvePairs = resolvePairs;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/omap.js
var require_omap = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/omap.js"(exports) {
    "use strict";
    var identity = require_identity();
    var toJS = require_toJS();
    var YAMLMap = require_YAMLMap();
    var YAMLSeq = require_YAMLSeq();
    var pairs = require_pairs();
    var YAMLOMap = class _YAMLOMap extends YAMLSeq.YAMLSeq {
      constructor() {
        super();
        this.add = YAMLMap.YAMLMap.prototype.add.bind(this);
        this.delete = YAMLMap.YAMLMap.prototype.delete.bind(this);
        this.get = YAMLMap.YAMLMap.prototype.get.bind(this);
        this.has = YAMLMap.YAMLMap.prototype.has.bind(this);
        this.set = YAMLMap.YAMLMap.prototype.set.bind(this);
        this.tag = _YAMLOMap.tag;
      }
      /**
       * If `ctx` is given, the return type is actually `Map<unknown, unknown>`,
       * but TypeScript won't allow widening the signature of a child method.
       */
      toJSON(_, ctx) {
        if (!ctx)
          return super.toJSON(_);
        const map = /* @__PURE__ */ new Map();
        if (ctx?.onCreate)
          ctx.onCreate(map);
        for (const pair of this.items) {
          let key, value;
          if (identity.isPair(pair)) {
            key = toJS.toJS(pair.key, "", ctx);
            value = toJS.toJS(pair.value, key, ctx);
          } else {
            key = toJS.toJS(pair, "", ctx);
          }
          if (map.has(key))
            throw new Error("Ordered maps must not include duplicate keys");
          map.set(key, value);
        }
        return map;
      }
      static from(schema, iterable, ctx) {
        const pairs$1 = pairs.createPairs(schema, iterable, ctx);
        const omap2 = new this();
        omap2.items = pairs$1.items;
        return omap2;
      }
    };
    YAMLOMap.tag = "tag:yaml.org,2002:omap";
    var omap = {
      collection: "seq",
      identify: (value) => value instanceof Map,
      nodeClass: YAMLOMap,
      default: false,
      tag: "tag:yaml.org,2002:omap",
      resolve(seq, onError) {
        const pairs$1 = pairs.resolvePairs(seq, onError);
        const seenKeys = [];
        for (const { key } of pairs$1.items) {
          if (identity.isScalar(key)) {
            if (seenKeys.includes(key.value)) {
              onError(`Ordered maps must not include duplicate keys: ${key.value}`);
            } else {
              seenKeys.push(key.value);
            }
          }
        }
        return Object.assign(new YAMLOMap(), pairs$1);
      },
      createNode: (schema, iterable, ctx) => YAMLOMap.from(schema, iterable, ctx)
    };
    exports.YAMLOMap = YAMLOMap;
    exports.omap = omap;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/bool.js
var require_bool2 = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/bool.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    function boolStringify({ value, source }, ctx) {
      const boolObj = value ? trueTag : falseTag;
      if (source && boolObj.test.test(source))
        return source;
      return value ? ctx.options.trueStr : ctx.options.falseStr;
    }
    var trueTag = {
      identify: (value) => value === true,
      default: true,
      tag: "tag:yaml.org,2002:bool",
      test: /^(?:Y|y|[Yy]es|YES|[Tt]rue|TRUE|[Oo]n|ON)$/,
      resolve: () => new Scalar.Scalar(true),
      stringify: boolStringify
    };
    var falseTag = {
      identify: (value) => value === false,
      default: true,
      tag: "tag:yaml.org,2002:bool",
      test: /^(?:N|n|[Nn]o|NO|[Ff]alse|FALSE|[Oo]ff|OFF)$/,
      resolve: () => new Scalar.Scalar(false),
      stringify: boolStringify
    };
    exports.falseTag = falseTag;
    exports.trueTag = trueTag;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/float.js
var require_float2 = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/float.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    var stringifyNumber = require_stringifyNumber();
    var floatNaN = {
      identify: (value) => typeof value === "number",
      default: true,
      tag: "tag:yaml.org,2002:float",
      test: /^(?:[-+]?\.(?:inf|Inf|INF)|\.nan|\.NaN|\.NAN)$/,
      resolve: (str) => str.slice(-3).toLowerCase() === "nan" ? NaN : str[0] === "-" ? Number.NEGATIVE_INFINITY : Number.POSITIVE_INFINITY,
      stringify: stringifyNumber.stringifyNumber
    };
    var floatExp = {
      identify: (value) => typeof value === "number",
      default: true,
      tag: "tag:yaml.org,2002:float",
      format: "EXP",
      test: /^[-+]?(?:[0-9][0-9_]*)?(?:\.[0-9_]*)?[eE][-+]?[0-9]+$/,
      resolve: (str) => parseFloat(str.replace(/_/g, "")),
      stringify(node) {
        const num = Number(node.value);
        return isFinite(num) ? num.toExponential() : stringifyNumber.stringifyNumber(node);
      }
    };
    var float = {
      identify: (value) => typeof value === "number",
      default: true,
      tag: "tag:yaml.org,2002:float",
      test: /^[-+]?(?:[0-9][0-9_]*)?\.[0-9_]*$/,
      resolve(str) {
        const node = new Scalar.Scalar(parseFloat(str.replace(/_/g, "")));
        const dot = str.indexOf(".");
        if (dot !== -1) {
          const f = str.substring(dot + 1).replace(/_/g, "");
          if (f[f.length - 1] === "0")
            node.minFractionDigits = f.length;
        }
        return node;
      },
      stringify: stringifyNumber.stringifyNumber
    };
    exports.float = float;
    exports.floatExp = floatExp;
    exports.floatNaN = floatNaN;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/int.js
var require_int2 = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/int.js"(exports) {
    "use strict";
    var stringifyNumber = require_stringifyNumber();
    var intIdentify = (value) => typeof value === "bigint" || Number.isInteger(value);
    function intResolve(str, offset, radix, { intAsBigInt }) {
      const sign = str[0];
      if (sign === "-" || sign === "+")
        offset += 1;
      str = str.substring(offset).replace(/_/g, "");
      if (intAsBigInt) {
        switch (radix) {
          case 2:
            str = `0b${str}`;
            break;
          case 8:
            str = `0o${str}`;
            break;
          case 16:
            str = `0x${str}`;
            break;
        }
        const n2 = BigInt(str);
        return sign === "-" ? BigInt(-1) * n2 : n2;
      }
      const n = parseInt(str, radix);
      return sign === "-" ? -1 * n : n;
    }
    function intStringify(node, radix, prefix) {
      const { value } = node;
      if (intIdentify(value)) {
        const str = value.toString(radix);
        return value < 0 ? "-" + prefix + str.substr(1) : prefix + str;
      }
      return stringifyNumber.stringifyNumber(node);
    }
    var intBin = {
      identify: intIdentify,
      default: true,
      tag: "tag:yaml.org,2002:int",
      format: "BIN",
      test: /^[-+]?0b[0-1_]+$/,
      resolve: (str, _onError, opt) => intResolve(str, 2, 2, opt),
      stringify: (node) => intStringify(node, 2, "0b")
    };
    var intOct = {
      identify: intIdentify,
      default: true,
      tag: "tag:yaml.org,2002:int",
      format: "OCT",
      test: /^[-+]?0[0-7_]+$/,
      resolve: (str, _onError, opt) => intResolve(str, 1, 8, opt),
      stringify: (node) => intStringify(node, 8, "0")
    };
    var int = {
      identify: intIdentify,
      default: true,
      tag: "tag:yaml.org,2002:int",
      test: /^[-+]?[0-9][0-9_]*$/,
      resolve: (str, _onError, opt) => intResolve(str, 0, 10, opt),
      stringify: stringifyNumber.stringifyNumber
    };
    var intHex = {
      identify: intIdentify,
      default: true,
      tag: "tag:yaml.org,2002:int",
      format: "HEX",
      test: /^[-+]?0x[0-9a-fA-F_]+$/,
      resolve: (str, _onError, opt) => intResolve(str, 2, 16, opt),
      stringify: (node) => intStringify(node, 16, "0x")
    };
    exports.int = int;
    exports.intBin = intBin;
    exports.intHex = intHex;
    exports.intOct = intOct;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/set.js
var require_set = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/set.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Pair = require_Pair();
    var YAMLMap = require_YAMLMap();
    var YAMLSet = class _YAMLSet extends YAMLMap.YAMLMap {
      constructor(schema) {
        super(schema);
        this.tag = _YAMLSet.tag;
      }
      add(key) {
        let pair;
        if (identity.isPair(key))
          pair = key;
        else if (key && typeof key === "object" && "key" in key && "value" in key && key.value === null)
          pair = new Pair.Pair(key.key, null);
        else
          pair = new Pair.Pair(key, null);
        const prev = YAMLMap.findPair(this.items, pair.key);
        if (!prev)
          this.items.push(pair);
      }
      /**
       * If `keepPair` is `true`, returns the Pair matching `key`.
       * Otherwise, returns the value of that Pair's key.
       */
      get(key, keepPair) {
        const pair = YAMLMap.findPair(this.items, key);
        return !keepPair && identity.isPair(pair) ? identity.isScalar(pair.key) ? pair.key.value : pair.key : pair;
      }
      set(key, value) {
        if (typeof value !== "boolean")
          throw new Error(`Expected boolean value for set(key, value) in a YAML set, not ${typeof value}`);
        const prev = YAMLMap.findPair(this.items, key);
        if (prev && !value) {
          this.items.splice(this.items.indexOf(prev), 1);
        } else if (!prev && value) {
          this.items.push(new Pair.Pair(key));
        }
      }
      toJSON(_, ctx) {
        return super.toJSON(_, ctx, Set);
      }
      toString(ctx, onComment, onChompKeep) {
        if (!ctx)
          return JSON.stringify(this);
        if (this.hasAllNullValues(true))
          return super.toString(Object.assign({}, ctx, { allNullValues: true }), onComment, onChompKeep);
        else
          throw new Error("Set items must all have null values");
      }
      static from(schema, iterable, ctx) {
        const { replacer } = ctx;
        const set2 = new this(schema);
        if (iterable && Symbol.iterator in Object(iterable))
          for (let value of iterable) {
            if (typeof replacer === "function")
              value = replacer.call(iterable, value, value);
            set2.items.push(Pair.createPair(value, null, ctx));
          }
        return set2;
      }
    };
    YAMLSet.tag = "tag:yaml.org,2002:set";
    var set = {
      collection: "map",
      identify: (value) => value instanceof Set,
      nodeClass: YAMLSet,
      default: false,
      tag: "tag:yaml.org,2002:set",
      createNode: (schema, iterable, ctx) => YAMLSet.from(schema, iterable, ctx),
      resolve(map, onError) {
        if (identity.isMap(map)) {
          if (map.hasAllNullValues(true))
            return Object.assign(new YAMLSet(), map);
          else
            onError("Set items must all have null values");
        } else
          onError("Expected a mapping for this tag");
        return map;
      }
    };
    exports.YAMLSet = YAMLSet;
    exports.set = set;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/timestamp.js
var require_timestamp = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/timestamp.js"(exports) {
    "use strict";
    var stringifyNumber = require_stringifyNumber();
    function parseSexagesimal(str, asBigInt) {
      const sign = str[0];
      const parts = sign === "-" || sign === "+" ? str.substring(1) : str;
      const num = (n) => asBigInt ? BigInt(n) : Number(n);
      const res = parts.replace(/_/g, "").split(":").reduce((res2, p) => res2 * num(60) + num(p), num(0));
      return sign === "-" ? num(-1) * res : res;
    }
    function stringifySexagesimal(node) {
      let { value } = node;
      let num = (n) => n;
      if (typeof value === "bigint")
        num = (n) => BigInt(n);
      else if (isNaN(value) || !isFinite(value))
        return stringifyNumber.stringifyNumber(node);
      let sign = "";
      if (value < 0) {
        sign = "-";
        value *= num(-1);
      }
      const _60 = num(60);
      const parts = [value % _60];
      if (value < 60) {
        parts.unshift(0);
      } else {
        value = (value - parts[0]) / _60;
        parts.unshift(value % _60);
        if (value >= 60) {
          value = (value - parts[0]) / _60;
          parts.unshift(value);
        }
      }
      return sign + parts.map((n) => String(n).padStart(2, "0")).join(":").replace(/000000\d*$/, "");
    }
    var intTime = {
      identify: (value) => typeof value === "bigint" || Number.isInteger(value),
      default: true,
      tag: "tag:yaml.org,2002:int",
      format: "TIME",
      test: /^[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+$/,
      resolve: (str, _onError, { intAsBigInt }) => parseSexagesimal(str, intAsBigInt),
      stringify: stringifySexagesimal
    };
    var floatTime = {
      identify: (value) => typeof value === "number",
      default: true,
      tag: "tag:yaml.org,2002:float",
      format: "TIME",
      test: /^[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*$/,
      resolve: (str) => parseSexagesimal(str, false),
      stringify: stringifySexagesimal
    };
    var timestamp = {
      identify: (value) => value instanceof Date,
      default: true,
      tag: "tag:yaml.org,2002:timestamp",
      // If the time zone is omitted, the timestamp is assumed to be specified in UTC. The time part
      // may be omitted altogether, resulting in a date format. In such a case, the time part is
      // assumed to be 00:00:00Z (start of day, UTC).
      test: RegExp("^([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})(?:(?:t|T|[ \\t]+)([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2}(\\.[0-9]+)?)(?:[ \\t]*(Z|[-+][012]?[0-9](?::[0-9]{2})?))?)?$"),
      resolve(str) {
        const match = str.match(timestamp.test);
        if (!match)
          throw new Error("!!timestamp expects a date, starting with yyyy-mm-dd");
        const [, year, month, day, hour, minute, second] = match.map(Number);
        const millisec = match[7] ? Number((match[7] + "00").substr(1, 3)) : 0;
        let date = Date.UTC(year, month - 1, day, hour || 0, minute || 0, second || 0, millisec);
        const tz = match[8];
        if (tz && tz !== "Z") {
          let d = parseSexagesimal(tz, false);
          if (Math.abs(d) < 30)
            d *= 60;
          date -= 6e4 * d;
        }
        return new Date(date);
      },
      stringify: ({ value }) => value?.toISOString().replace(/(T00:00:00)?\.000Z$/, "") ?? ""
    };
    exports.floatTime = floatTime;
    exports.intTime = intTime;
    exports.timestamp = timestamp;
  }
});

// node_modules/yaml/dist/schema/yaml-1.1/schema.js
var require_schema3 = __commonJS({
  "node_modules/yaml/dist/schema/yaml-1.1/schema.js"(exports) {
    "use strict";
    var map = require_map();
    var _null = require_null();
    var seq = require_seq();
    var string = require_string();
    var binary = require_binary();
    var bool = require_bool2();
    var float = require_float2();
    var int = require_int2();
    var merge = require_merge();
    var omap = require_omap();
    var pairs = require_pairs();
    var set = require_set();
    var timestamp = require_timestamp();
    var schema = [
      map.map,
      seq.seq,
      string.string,
      _null.nullTag,
      bool.trueTag,
      bool.falseTag,
      int.intBin,
      int.intOct,
      int.int,
      int.intHex,
      float.floatNaN,
      float.floatExp,
      float.float,
      binary.binary,
      merge.merge,
      omap.omap,
      pairs.pairs,
      set.set,
      timestamp.intTime,
      timestamp.floatTime,
      timestamp.timestamp
    ];
    exports.schema = schema;
  }
});

// node_modules/yaml/dist/schema/tags.js
var require_tags = __commonJS({
  "node_modules/yaml/dist/schema/tags.js"(exports) {
    "use strict";
    var map = require_map();
    var _null = require_null();
    var seq = require_seq();
    var string = require_string();
    var bool = require_bool();
    var float = require_float();
    var int = require_int();
    var schema = require_schema();
    var schema$1 = require_schema2();
    var binary = require_binary();
    var merge = require_merge();
    var omap = require_omap();
    var pairs = require_pairs();
    var schema$2 = require_schema3();
    var set = require_set();
    var timestamp = require_timestamp();
    var schemas = /* @__PURE__ */ new Map([
      ["core", schema.schema],
      ["failsafe", [map.map, seq.seq, string.string]],
      ["json", schema$1.schema],
      ["yaml11", schema$2.schema],
      ["yaml-1.1", schema$2.schema]
    ]);
    var tagsByName = {
      binary: binary.binary,
      bool: bool.boolTag,
      float: float.float,
      floatExp: float.floatExp,
      floatNaN: float.floatNaN,
      floatTime: timestamp.floatTime,
      int: int.int,
      intHex: int.intHex,
      intOct: int.intOct,
      intTime: timestamp.intTime,
      map: map.map,
      merge: merge.merge,
      null: _null.nullTag,
      omap: omap.omap,
      pairs: pairs.pairs,
      seq: seq.seq,
      set: set.set,
      timestamp: timestamp.timestamp
    };
    var coreKnownTags = {
      "tag:yaml.org,2002:binary": binary.binary,
      "tag:yaml.org,2002:merge": merge.merge,
      "tag:yaml.org,2002:omap": omap.omap,
      "tag:yaml.org,2002:pairs": pairs.pairs,
      "tag:yaml.org,2002:set": set.set,
      "tag:yaml.org,2002:timestamp": timestamp.timestamp
    };
    function getTags(customTags, schemaName, addMergeTag) {
      const schemaTags = schemas.get(schemaName);
      if (schemaTags && !customTags) {
        return addMergeTag && !schemaTags.includes(merge.merge) ? schemaTags.concat(merge.merge) : schemaTags.slice();
      }
      let tags = schemaTags;
      if (!tags) {
        if (Array.isArray(customTags))
          tags = [];
        else {
          const keys = Array.from(schemas.keys()).filter((key) => key !== "yaml11").map((key) => JSON.stringify(key)).join(", ");
          throw new Error(`Unknown schema "${schemaName}"; use one of ${keys} or define customTags array`);
        }
      }
      if (Array.isArray(customTags)) {
        for (const tag of customTags)
          tags = tags.concat(tag);
      } else if (typeof customTags === "function") {
        tags = customTags(tags.slice());
      }
      if (addMergeTag)
        tags = tags.concat(merge.merge);
      return tags.reduce((tags2, tag) => {
        const tagObj = typeof tag === "string" ? tagsByName[tag] : tag;
        if (!tagObj) {
          const tagName = JSON.stringify(tag);
          const keys = Object.keys(tagsByName).map((key) => JSON.stringify(key)).join(", ");
          throw new Error(`Unknown custom tag ${tagName}; use one of ${keys}`);
        }
        if (!tags2.includes(tagObj))
          tags2.push(tagObj);
        return tags2;
      }, []);
    }
    exports.coreKnownTags = coreKnownTags;
    exports.getTags = getTags;
  }
});

// node_modules/yaml/dist/schema/Schema.js
var require_Schema = __commonJS({
  "node_modules/yaml/dist/schema/Schema.js"(exports) {
    "use strict";
    var identity = require_identity();
    var map = require_map();
    var seq = require_seq();
    var string = require_string();
    var tags = require_tags();
    var sortMapEntriesByKey = (a, b) => a.key < b.key ? -1 : a.key > b.key ? 1 : 0;
    var Schema = class _Schema {
      constructor({ compat, customTags, merge, resolveKnownTags, schema, sortMapEntries, toStringDefaults }) {
        this.compat = Array.isArray(compat) ? tags.getTags(compat, "compat") : compat ? tags.getTags(null, compat) : null;
        this.name = typeof schema === "string" && schema || "core";
        this.knownTags = resolveKnownTags ? tags.coreKnownTags : {};
        this.tags = tags.getTags(customTags, this.name, merge);
        this.toStringOptions = toStringDefaults ?? null;
        Object.defineProperty(this, identity.MAP, { value: map.map });
        Object.defineProperty(this, identity.SCALAR, { value: string.string });
        Object.defineProperty(this, identity.SEQ, { value: seq.seq });
        this.sortMapEntries = typeof sortMapEntries === "function" ? sortMapEntries : sortMapEntries === true ? sortMapEntriesByKey : null;
      }
      clone() {
        const copy = Object.create(_Schema.prototype, Object.getOwnPropertyDescriptors(this));
        copy.tags = this.tags.slice();
        return copy;
      }
    };
    exports.Schema = Schema;
  }
});

// node_modules/yaml/dist/stringify/stringifyDocument.js
var require_stringifyDocument = __commonJS({
  "node_modules/yaml/dist/stringify/stringifyDocument.js"(exports) {
    "use strict";
    var identity = require_identity();
    var stringify = require_stringify();
    var stringifyComment = require_stringifyComment();
    function stringifyDocument(doc, options) {
      const lines = [];
      let hasDirectives = options.directives === true;
      if (options.directives !== false && doc.directives) {
        const dir = doc.directives.toString(doc);
        if (dir) {
          lines.push(dir);
          hasDirectives = true;
        } else if (doc.directives.docStart)
          hasDirectives = true;
      }
      if (hasDirectives)
        lines.push("---");
      const ctx = stringify.createStringifyContext(doc, options);
      const { commentString } = ctx.options;
      if (doc.commentBefore) {
        if (lines.length !== 1)
          lines.unshift("");
        const cs = commentString(doc.commentBefore);
        lines.unshift(stringifyComment.indentComment(cs, ""));
      }
      let chompKeep = false;
      let contentComment = null;
      if (doc.contents) {
        if (identity.isNode(doc.contents)) {
          if (doc.contents.spaceBefore && hasDirectives)
            lines.push("");
          if (doc.contents.commentBefore) {
            const cs = commentString(doc.contents.commentBefore);
            lines.push(stringifyComment.indentComment(cs, ""));
          }
          ctx.forceBlockIndent = !!doc.comment;
          contentComment = doc.contents.comment;
        }
        const onChompKeep = contentComment ? void 0 : () => chompKeep = true;
        let body = stringify.stringify(doc.contents, ctx, () => contentComment = null, onChompKeep);
        if (contentComment)
          body += stringifyComment.lineComment(body, "", commentString(contentComment));
        if ((body[0] === "|" || body[0] === ">") && lines[lines.length - 1] === "---") {
          lines[lines.length - 1] = `--- ${body}`;
        } else
          lines.push(body);
      } else {
        lines.push(stringify.stringify(doc.contents, ctx));
      }
      if (doc.directives?.docEnd) {
        if (doc.comment) {
          const cs = commentString(doc.comment);
          if (cs.includes("\n")) {
            lines.push("...");
            lines.push(stringifyComment.indentComment(cs, ""));
          } else {
            lines.push(`... ${cs}`);
          }
        } else {
          lines.push("...");
        }
      } else {
        let dc = doc.comment;
        if (dc && chompKeep)
          dc = dc.replace(/^\n+/, "");
        if (dc) {
          if ((!chompKeep || contentComment) && lines[lines.length - 1] !== "")
            lines.push("");
          lines.push(stringifyComment.indentComment(commentString(dc), ""));
        }
      }
      return lines.join("\n") + "\n";
    }
    exports.stringifyDocument = stringifyDocument;
  }
});

// node_modules/yaml/dist/doc/Document.js
var require_Document = __commonJS({
  "node_modules/yaml/dist/doc/Document.js"(exports) {
    "use strict";
    var Alias = require_Alias();
    var Collection = require_Collection();
    var identity = require_identity();
    var Pair = require_Pair();
    var toJS = require_toJS();
    var Schema = require_Schema();
    var stringifyDocument = require_stringifyDocument();
    var anchors = require_anchors();
    var applyReviver = require_applyReviver();
    var createNode = require_createNode();
    var directives = require_directives();
    var Document = class _Document {
      constructor(value, replacer, options) {
        this.commentBefore = null;
        this.comment = null;
        this.errors = [];
        this.warnings = [];
        Object.defineProperty(this, identity.NODE_TYPE, { value: identity.DOC });
        let _replacer = null;
        if (typeof replacer === "function" || Array.isArray(replacer)) {
          _replacer = replacer;
        } else if (options === void 0 && replacer) {
          options = replacer;
          replacer = void 0;
        }
        const opt = Object.assign({
          intAsBigInt: false,
          keepSourceTokens: false,
          logLevel: "warn",
          prettyErrors: true,
          strict: true,
          stringKeys: false,
          uniqueKeys: true,
          version: "1.2"
        }, options);
        this.options = opt;
        let { version } = opt;
        if (options?._directives) {
          this.directives = options._directives.atDocument();
          if (this.directives.yaml.explicit)
            version = this.directives.yaml.version;
        } else
          this.directives = new directives.Directives({ version });
        this.setSchema(version, options);
        this.contents = value === void 0 ? null : this.createNode(value, _replacer, options);
      }
      /**
       * Create a deep copy of this Document and its contents.
       *
       * Custom Node values that inherit from `Object` still refer to their original instances.
       */
      clone() {
        const copy = Object.create(_Document.prototype, {
          [identity.NODE_TYPE]: { value: identity.DOC }
        });
        copy.commentBefore = this.commentBefore;
        copy.comment = this.comment;
        copy.errors = this.errors.slice();
        copy.warnings = this.warnings.slice();
        copy.options = Object.assign({}, this.options);
        if (this.directives)
          copy.directives = this.directives.clone();
        copy.schema = this.schema.clone();
        copy.contents = identity.isNode(this.contents) ? this.contents.clone(copy.schema) : this.contents;
        if (this.range)
          copy.range = this.range.slice();
        return copy;
      }
      /** Adds a value to the document. */
      add(value) {
        if (assertCollection(this.contents))
          this.contents.add(value);
      }
      /** Adds a value to the document. */
      addIn(path17, value) {
        if (assertCollection(this.contents))
          this.contents.addIn(path17, value);
      }
      /**
       * Create a new `Alias` node, ensuring that the target `node` has the required anchor.
       *
       * If `node` already has an anchor, `name` is ignored.
       * Otherwise, the `node.anchor` value will be set to `name`,
       * or if an anchor with that name is already present in the document,
       * `name` will be used as a prefix for a new unique anchor.
       * If `name` is undefined, the generated anchor will use 'a' as a prefix.
       */
      createAlias(node, name) {
        if (!node.anchor) {
          const prev = anchors.anchorNames(this);
          node.anchor = // eslint-disable-next-line @typescript-eslint/prefer-nullish-coalescing
          !name || prev.has(name) ? anchors.findNewAnchor(name || "a", prev) : name;
        }
        return new Alias.Alias(node.anchor);
      }
      createNode(value, replacer, options) {
        let _replacer = void 0;
        if (typeof replacer === "function") {
          value = replacer.call({ "": value }, "", value);
          _replacer = replacer;
        } else if (Array.isArray(replacer)) {
          const keyToStr = (v) => typeof v === "number" || v instanceof String || v instanceof Number;
          const asStr = replacer.filter(keyToStr).map(String);
          if (asStr.length > 0)
            replacer = replacer.concat(asStr);
          _replacer = replacer;
        } else if (options === void 0 && replacer) {
          options = replacer;
          replacer = void 0;
        }
        const { aliasDuplicateObjects, anchorPrefix, flow, keepUndefined, onTagObj, tag } = options ?? {};
        const { onAnchor, setAnchors, sourceObjects } = anchors.createNodeAnchors(
          this,
          // eslint-disable-next-line @typescript-eslint/prefer-nullish-coalescing
          anchorPrefix || "a"
        );
        const ctx = {
          aliasDuplicateObjects: aliasDuplicateObjects ?? true,
          keepUndefined: keepUndefined ?? false,
          onAnchor,
          onTagObj,
          replacer: _replacer,
          schema: this.schema,
          sourceObjects
        };
        const node = createNode.createNode(value, tag, ctx);
        if (flow && identity.isCollection(node))
          node.flow = true;
        setAnchors();
        return node;
      }
      /**
       * Convert a key and a value into a `Pair` using the current schema,
       * recursively wrapping all values as `Scalar` or `Collection` nodes.
       */
      createPair(key, value, options = {}) {
        const k = this.createNode(key, null, options);
        const v = this.createNode(value, null, options);
        return new Pair.Pair(k, v);
      }
      /**
       * Removes a value from the document.
       * @returns `true` if the item was found and removed.
       */
      delete(key) {
        return assertCollection(this.contents) ? this.contents.delete(key) : false;
      }
      /**
       * Removes a value from the document.
       * @returns `true` if the item was found and removed.
       */
      deleteIn(path17) {
        if (Collection.isEmptyPath(path17)) {
          if (this.contents == null)
            return false;
          this.contents = null;
          return true;
        }
        return assertCollection(this.contents) ? this.contents.deleteIn(path17) : false;
      }
      /**
       * Returns item at `key`, or `undefined` if not found. By default unwraps
       * scalar values from their surrounding node; to disable set `keepScalar` to
       * `true` (collections are always returned intact).
       */
      get(key, keepScalar) {
        return identity.isCollection(this.contents) ? this.contents.get(key, keepScalar) : void 0;
      }
      /**
       * Returns item at `path`, or `undefined` if not found. By default unwraps
       * scalar values from their surrounding node; to disable set `keepScalar` to
       * `true` (collections are always returned intact).
       */
      getIn(path17, keepScalar) {
        if (Collection.isEmptyPath(path17))
          return !keepScalar && identity.isScalar(this.contents) ? this.contents.value : this.contents;
        return identity.isCollection(this.contents) ? this.contents.getIn(path17, keepScalar) : void 0;
      }
      /**
       * Checks if the document includes a value with the key `key`.
       */
      has(key) {
        return identity.isCollection(this.contents) ? this.contents.has(key) : false;
      }
      /**
       * Checks if the document includes a value at `path`.
       */
      hasIn(path17) {
        if (Collection.isEmptyPath(path17))
          return this.contents !== void 0;
        return identity.isCollection(this.contents) ? this.contents.hasIn(path17) : false;
      }
      /**
       * Sets a value in this document. For `!!set`, `value` needs to be a
       * boolean to add/remove the item from the set.
       */
      set(key, value) {
        if (this.contents == null) {
          this.contents = Collection.collectionFromPath(this.schema, [key], value);
        } else if (assertCollection(this.contents)) {
          this.contents.set(key, value);
        }
      }
      /**
       * Sets a value in this document. For `!!set`, `value` needs to be a
       * boolean to add/remove the item from the set.
       */
      setIn(path17, value) {
        if (Collection.isEmptyPath(path17)) {
          this.contents = value;
        } else if (this.contents == null) {
          this.contents = Collection.collectionFromPath(this.schema, Array.from(path17), value);
        } else if (assertCollection(this.contents)) {
          this.contents.setIn(path17, value);
        }
      }
      /**
       * Change the YAML version and schema used by the document.
       * A `null` version disables support for directives, explicit tags, anchors, and aliases.
       * It also requires the `schema` option to be given as a `Schema` instance value.
       *
       * Overrides all previously set schema options.
       */
      setSchema(version, options = {}) {
        if (typeof version === "number")
          version = String(version);
        let opt;
        switch (version) {
          case "1.1":
            if (this.directives)
              this.directives.yaml.version = "1.1";
            else
              this.directives = new directives.Directives({ version: "1.1" });
            opt = { resolveKnownTags: false, schema: "yaml-1.1" };
            break;
          case "1.2":
          case "next":
            if (this.directives)
              this.directives.yaml.version = version;
            else
              this.directives = new directives.Directives({ version });
            opt = { resolveKnownTags: true, schema: "core" };
            break;
          case null:
            if (this.directives)
              delete this.directives;
            opt = null;
            break;
          default: {
            const sv = JSON.stringify(version);
            throw new Error(`Expected '1.1', '1.2' or null as first argument, but found: ${sv}`);
          }
        }
        if (options.schema instanceof Object)
          this.schema = options.schema;
        else if (opt)
          this.schema = new Schema.Schema(Object.assign(opt, options));
        else
          throw new Error(`With a null YAML version, the { schema: Schema } option is required`);
      }
      // json & jsonArg are only used from toJSON()
      toJS({ json, jsonArg, mapAsMap, maxAliasCount, onAnchor, reviver } = {}) {
        const ctx = {
          anchors: /* @__PURE__ */ new Map(),
          doc: this,
          keep: !json,
          mapAsMap: mapAsMap === true,
          mapKeyWarned: false,
          maxAliasCount: typeof maxAliasCount === "number" ? maxAliasCount : 100
        };
        const res = toJS.toJS(this.contents, jsonArg ?? "", ctx);
        if (typeof onAnchor === "function")
          for (const { count, res: res2 } of ctx.anchors.values())
            onAnchor(res2, count);
        return typeof reviver === "function" ? applyReviver.applyReviver(reviver, { "": res }, "", res) : res;
      }
      /**
       * A JSON representation of the document `contents`.
       *
       * @param jsonArg Used by `JSON.stringify` to indicate the array index or
       *   property name.
       */
      toJSON(jsonArg, onAnchor) {
        return this.toJS({ json: true, jsonArg, mapAsMap: false, onAnchor });
      }
      /** A YAML representation of the document. */
      toString(options = {}) {
        if (this.errors.length > 0)
          throw new Error("Document with errors cannot be stringified");
        if ("indent" in options && (!Number.isInteger(options.indent) || Number(options.indent) <= 0)) {
          const s = JSON.stringify(options.indent);
          throw new Error(`"indent" option must be a positive integer, not ${s}`);
        }
        return stringifyDocument.stringifyDocument(this, options);
      }
    };
    function assertCollection(contents) {
      if (identity.isCollection(contents))
        return true;
      throw new Error("Expected a YAML collection as document contents");
    }
    exports.Document = Document;
  }
});

// node_modules/yaml/dist/errors.js
var require_errors = __commonJS({
  "node_modules/yaml/dist/errors.js"(exports) {
    "use strict";
    var YAMLError = class extends Error {
      constructor(name, pos, code, message) {
        super();
        this.name = name;
        this.code = code;
        this.message = message;
        this.pos = pos;
      }
    };
    var YAMLParseError = class extends YAMLError {
      constructor(pos, code, message) {
        super("YAMLParseError", pos, code, message);
      }
    };
    var YAMLWarning = class extends YAMLError {
      constructor(pos, code, message) {
        super("YAMLWarning", pos, code, message);
      }
    };
    var prettifyError = (src, lc) => (error) => {
      if (error.pos[0] === -1)
        return;
      error.linePos = error.pos.map((pos) => lc.linePos(pos));
      const { line, col } = error.linePos[0];
      error.message += ` at line ${line}, column ${col}`;
      let ci = col - 1;
      let lineStr = src.substring(lc.lineStarts[line - 1], lc.lineStarts[line]).replace(/[\n\r]+$/, "");
      if (ci >= 60 && lineStr.length > 80) {
        const trimStart = Math.min(ci - 39, lineStr.length - 79);
        lineStr = "\u2026" + lineStr.substring(trimStart);
        ci -= trimStart - 1;
      }
      if (lineStr.length > 80)
        lineStr = lineStr.substring(0, 79) + "\u2026";
      if (line > 1 && /^ *$/.test(lineStr.substring(0, ci))) {
        let prev = src.substring(lc.lineStarts[line - 2], lc.lineStarts[line - 1]);
        if (prev.length > 80)
          prev = prev.substring(0, 79) + "\u2026\n";
        lineStr = prev + lineStr;
      }
      if (/[^ ]/.test(lineStr)) {
        let count = 1;
        const end = error.linePos[1];
        if (end?.line === line && end.col > col) {
          count = Math.max(1, Math.min(end.col - col, 80 - ci));
        }
        const pointer = " ".repeat(ci) + "^".repeat(count);
        error.message += `:

${lineStr}
${pointer}
`;
      }
    };
    exports.YAMLError = YAMLError;
    exports.YAMLParseError = YAMLParseError;
    exports.YAMLWarning = YAMLWarning;
    exports.prettifyError = prettifyError;
  }
});

// node_modules/yaml/dist/compose/resolve-props.js
var require_resolve_props = __commonJS({
  "node_modules/yaml/dist/compose/resolve-props.js"(exports) {
    "use strict";
    function resolveProps(tokens, { flow, indicator, next, offset, onError, parentIndent, startOnNewline }) {
      let spaceBefore = false;
      let atNewline = startOnNewline;
      let hasSpace = startOnNewline;
      let comment = "";
      let commentSep = "";
      let hasNewline = false;
      let reqSpace = false;
      let tab = null;
      let anchor = null;
      let tag = null;
      let newlineAfterProp = null;
      let comma = null;
      let found = null;
      let start = null;
      for (const token of tokens) {
        if (reqSpace) {
          if (token.type !== "space" && token.type !== "newline" && token.type !== "comma")
            onError(token.offset, "MISSING_CHAR", "Tags and anchors must be separated from the next token by white space");
          reqSpace = false;
        }
        if (tab) {
          if (atNewline && token.type !== "comment" && token.type !== "newline") {
            onError(tab, "TAB_AS_INDENT", "Tabs are not allowed as indentation");
          }
          tab = null;
        }
        switch (token.type) {
          case "space":
            if (!flow && (indicator !== "doc-start" || next?.type !== "flow-collection") && token.source.includes("	")) {
              tab = token;
            }
            hasSpace = true;
            break;
          case "comment": {
            if (!hasSpace)
              onError(token, "MISSING_CHAR", "Comments must be separated from other tokens by white space characters");
            const cb = token.source.substring(1) || " ";
            if (!comment)
              comment = cb;
            else
              comment += commentSep + cb;
            commentSep = "";
            atNewline = false;
            break;
          }
          case "newline":
            if (atNewline) {
              if (comment)
                comment += token.source;
              else if (!found || indicator !== "seq-item-ind")
                spaceBefore = true;
            } else
              commentSep += token.source;
            atNewline = true;
            hasNewline = true;
            if (anchor || tag)
              newlineAfterProp = token;
            hasSpace = true;
            break;
          case "anchor":
            if (anchor)
              onError(token, "MULTIPLE_ANCHORS", "A node can have at most one anchor");
            if (token.source.endsWith(":"))
              onError(token.offset + token.source.length - 1, "BAD_ALIAS", "Anchor ending in : is ambiguous", true);
            anchor = token;
            start ?? (start = token.offset);
            atNewline = false;
            hasSpace = false;
            reqSpace = true;
            break;
          case "tag": {
            if (tag)
              onError(token, "MULTIPLE_TAGS", "A node can have at most one tag");
            tag = token;
            start ?? (start = token.offset);
            atNewline = false;
            hasSpace = false;
            reqSpace = true;
            break;
          }
          case indicator:
            if (anchor || tag)
              onError(token, "BAD_PROP_ORDER", `Anchors and tags must be after the ${token.source} indicator`);
            if (found)
              onError(token, "UNEXPECTED_TOKEN", `Unexpected ${token.source} in ${flow ?? "collection"}`);
            found = token;
            atNewline = indicator === "seq-item-ind" || indicator === "explicit-key-ind";
            hasSpace = false;
            break;
          case "comma":
            if (flow) {
              if (comma)
                onError(token, "UNEXPECTED_TOKEN", `Unexpected , in ${flow}`);
              comma = token;
              atNewline = false;
              hasSpace = false;
              break;
            }
          // else fallthrough
          default:
            onError(token, "UNEXPECTED_TOKEN", `Unexpected ${token.type} token`);
            atNewline = false;
            hasSpace = false;
        }
      }
      const last = tokens[tokens.length - 1];
      const end = last ? last.offset + last.source.length : offset;
      if (reqSpace && next && next.type !== "space" && next.type !== "newline" && next.type !== "comma" && (next.type !== "scalar" || next.source !== "")) {
        onError(next.offset, "MISSING_CHAR", "Tags and anchors must be separated from the next token by white space");
      }
      if (tab && (atNewline && tab.indent <= parentIndent || next?.type === "block-map" || next?.type === "block-seq"))
        onError(tab, "TAB_AS_INDENT", "Tabs are not allowed as indentation");
      return {
        comma,
        found,
        spaceBefore,
        comment,
        hasNewline,
        anchor,
        tag,
        newlineAfterProp,
        end,
        start: start ?? end
      };
    }
    exports.resolveProps = resolveProps;
  }
});

// node_modules/yaml/dist/compose/util-contains-newline.js
var require_util_contains_newline = __commonJS({
  "node_modules/yaml/dist/compose/util-contains-newline.js"(exports) {
    "use strict";
    function containsNewline(key) {
      if (!key)
        return null;
      switch (key.type) {
        case "alias":
        case "scalar":
        case "double-quoted-scalar":
        case "single-quoted-scalar":
          if (key.source.includes("\n"))
            return true;
          if (key.end) {
            for (const st of key.end)
              if (st.type === "newline")
                return true;
          }
          return false;
        case "flow-collection":
          for (const it of key.items) {
            for (const st of it.start)
              if (st.type === "newline")
                return true;
            if (it.sep) {
              for (const st of it.sep)
                if (st.type === "newline")
                  return true;
            }
            if (containsNewline(it.key) || containsNewline(it.value))
              return true;
          }
          return false;
        default:
          return true;
      }
    }
    exports.containsNewline = containsNewline;
  }
});

// node_modules/yaml/dist/compose/util-flow-indent-check.js
var require_util_flow_indent_check = __commonJS({
  "node_modules/yaml/dist/compose/util-flow-indent-check.js"(exports) {
    "use strict";
    var utilContainsNewline = require_util_contains_newline();
    function flowIndentCheck(indent, fc, onError) {
      if (fc?.type === "flow-collection") {
        const end = fc.end[0];
        if (end.indent === indent && (end.source === "]" || end.source === "}") && utilContainsNewline.containsNewline(fc)) {
          const msg = "Flow end indicator should be more indented than parent";
          onError(end, "BAD_INDENT", msg, true);
        }
      }
    }
    exports.flowIndentCheck = flowIndentCheck;
  }
});

// node_modules/yaml/dist/compose/util-map-includes.js
var require_util_map_includes = __commonJS({
  "node_modules/yaml/dist/compose/util-map-includes.js"(exports) {
    "use strict";
    var identity = require_identity();
    function mapIncludes(ctx, items, search) {
      const { uniqueKeys } = ctx.options;
      if (uniqueKeys === false)
        return false;
      const isEqual = typeof uniqueKeys === "function" ? uniqueKeys : (a, b) => a === b || identity.isScalar(a) && identity.isScalar(b) && a.value === b.value;
      return items.some((pair) => isEqual(pair.key, search));
    }
    exports.mapIncludes = mapIncludes;
  }
});

// node_modules/yaml/dist/compose/resolve-block-map.js
var require_resolve_block_map = __commonJS({
  "node_modules/yaml/dist/compose/resolve-block-map.js"(exports) {
    "use strict";
    var Pair = require_Pair();
    var YAMLMap = require_YAMLMap();
    var resolveProps = require_resolve_props();
    var utilContainsNewline = require_util_contains_newline();
    var utilFlowIndentCheck = require_util_flow_indent_check();
    var utilMapIncludes = require_util_map_includes();
    var startColMsg = "All mapping items must start at the same column";
    function resolveBlockMap({ composeNode, composeEmptyNode }, ctx, bm, onError, tag) {
      const NodeClass = tag?.nodeClass ?? YAMLMap.YAMLMap;
      const map = new NodeClass(ctx.schema);
      if (ctx.atRoot)
        ctx.atRoot = false;
      let offset = bm.offset;
      let commentEnd = null;
      for (const collItem of bm.items) {
        const { start, key, sep, value } = collItem;
        const keyProps = resolveProps.resolveProps(start, {
          indicator: "explicit-key-ind",
          next: key ?? sep?.[0],
          offset,
          onError,
          parentIndent: bm.indent,
          startOnNewline: true
        });
        const implicitKey = !keyProps.found;
        if (implicitKey) {
          if (key) {
            if (key.type === "block-seq")
              onError(offset, "BLOCK_AS_IMPLICIT_KEY", "A block sequence may not be used as an implicit map key");
            else if ("indent" in key && key.indent !== bm.indent)
              onError(offset, "BAD_INDENT", startColMsg);
          }
          if (!keyProps.anchor && !keyProps.tag && !sep) {
            commentEnd = keyProps.end;
            if (keyProps.comment) {
              if (map.comment)
                map.comment += "\n" + keyProps.comment;
              else
                map.comment = keyProps.comment;
            }
            continue;
          }
          if (keyProps.newlineAfterProp || utilContainsNewline.containsNewline(key)) {
            onError(key ?? start[start.length - 1], "MULTILINE_IMPLICIT_KEY", "Implicit keys need to be on a single line");
          }
        } else if (keyProps.found?.indent !== bm.indent) {
          onError(offset, "BAD_INDENT", startColMsg);
        }
        ctx.atKey = true;
        const keyStart = keyProps.end;
        const keyNode = key ? composeNode(ctx, key, keyProps, onError) : composeEmptyNode(ctx, keyStart, start, null, keyProps, onError);
        if (ctx.schema.compat)
          utilFlowIndentCheck.flowIndentCheck(bm.indent, key, onError);
        ctx.atKey = false;
        if (utilMapIncludes.mapIncludes(ctx, map.items, keyNode))
          onError(keyStart, "DUPLICATE_KEY", "Map keys must be unique");
        const valueProps = resolveProps.resolveProps(sep ?? [], {
          indicator: "map-value-ind",
          next: value,
          offset: keyNode.range[2],
          onError,
          parentIndent: bm.indent,
          startOnNewline: !key || key.type === "block-scalar"
        });
        offset = valueProps.end;
        if (valueProps.found) {
          if (implicitKey) {
            if (value?.type === "block-map" && !valueProps.hasNewline)
              onError(offset, "BLOCK_AS_IMPLICIT_KEY", "Nested mappings are not allowed in compact mappings");
            if (ctx.options.strict && keyProps.start < valueProps.found.offset - 1024)
              onError(keyNode.range, "KEY_OVER_1024_CHARS", "The : indicator must be at most 1024 chars after the start of an implicit block mapping key");
          }
          const valueNode = value ? composeNode(ctx, value, valueProps, onError) : composeEmptyNode(ctx, offset, sep, null, valueProps, onError);
          if (ctx.schema.compat)
            utilFlowIndentCheck.flowIndentCheck(bm.indent, value, onError);
          offset = valueNode.range[2];
          const pair = new Pair.Pair(keyNode, valueNode);
          if (ctx.options.keepSourceTokens)
            pair.srcToken = collItem;
          map.items.push(pair);
        } else {
          if (implicitKey)
            onError(keyNode.range, "MISSING_CHAR", "Implicit map keys need to be followed by map values");
          if (valueProps.comment) {
            if (keyNode.comment)
              keyNode.comment += "\n" + valueProps.comment;
            else
              keyNode.comment = valueProps.comment;
          }
          const pair = new Pair.Pair(keyNode);
          if (ctx.options.keepSourceTokens)
            pair.srcToken = collItem;
          map.items.push(pair);
        }
      }
      if (commentEnd && commentEnd < offset)
        onError(commentEnd, "IMPOSSIBLE", "Map comment with trailing content");
      map.range = [bm.offset, offset, commentEnd ?? offset];
      return map;
    }
    exports.resolveBlockMap = resolveBlockMap;
  }
});

// node_modules/yaml/dist/compose/resolve-block-seq.js
var require_resolve_block_seq = __commonJS({
  "node_modules/yaml/dist/compose/resolve-block-seq.js"(exports) {
    "use strict";
    var YAMLSeq = require_YAMLSeq();
    var resolveProps = require_resolve_props();
    var utilFlowIndentCheck = require_util_flow_indent_check();
    function resolveBlockSeq({ composeNode, composeEmptyNode }, ctx, bs, onError, tag) {
      const NodeClass = tag?.nodeClass ?? YAMLSeq.YAMLSeq;
      const seq = new NodeClass(ctx.schema);
      if (ctx.atRoot)
        ctx.atRoot = false;
      if (ctx.atKey)
        ctx.atKey = false;
      let offset = bs.offset;
      let commentEnd = null;
      for (const { start, value } of bs.items) {
        const props = resolveProps.resolveProps(start, {
          indicator: "seq-item-ind",
          next: value,
          offset,
          onError,
          parentIndent: bs.indent,
          startOnNewline: true
        });
        if (!props.found) {
          if (props.anchor || props.tag || value) {
            if (value?.type === "block-seq")
              onError(props.end, "BAD_INDENT", "All sequence items must start at the same column");
            else
              onError(offset, "MISSING_CHAR", "Sequence item without - indicator");
          } else {
            commentEnd = props.end;
            if (props.comment)
              seq.comment = props.comment;
            continue;
          }
        }
        const node = value ? composeNode(ctx, value, props, onError) : composeEmptyNode(ctx, props.end, start, null, props, onError);
        if (ctx.schema.compat)
          utilFlowIndentCheck.flowIndentCheck(bs.indent, value, onError);
        offset = node.range[2];
        seq.items.push(node);
      }
      seq.range = [bs.offset, offset, commentEnd ?? offset];
      return seq;
    }
    exports.resolveBlockSeq = resolveBlockSeq;
  }
});

// node_modules/yaml/dist/compose/resolve-end.js
var require_resolve_end = __commonJS({
  "node_modules/yaml/dist/compose/resolve-end.js"(exports) {
    "use strict";
    function resolveEnd(end, offset, reqSpace, onError) {
      let comment = "";
      if (end) {
        let hasSpace = false;
        let sep = "";
        for (const token of end) {
          const { source, type } = token;
          switch (type) {
            case "space":
              hasSpace = true;
              break;
            case "comment": {
              if (reqSpace && !hasSpace)
                onError(token, "MISSING_CHAR", "Comments must be separated from other tokens by white space characters");
              const cb = source.substring(1) || " ";
              if (!comment)
                comment = cb;
              else
                comment += sep + cb;
              sep = "";
              break;
            }
            case "newline":
              if (comment)
                sep += source;
              hasSpace = true;
              break;
            default:
              onError(token, "UNEXPECTED_TOKEN", `Unexpected ${type} at node end`);
          }
          offset += source.length;
        }
      }
      return { comment, offset };
    }
    exports.resolveEnd = resolveEnd;
  }
});

// node_modules/yaml/dist/compose/resolve-flow-collection.js
var require_resolve_flow_collection = __commonJS({
  "node_modules/yaml/dist/compose/resolve-flow-collection.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Pair = require_Pair();
    var YAMLMap = require_YAMLMap();
    var YAMLSeq = require_YAMLSeq();
    var resolveEnd = require_resolve_end();
    var resolveProps = require_resolve_props();
    var utilContainsNewline = require_util_contains_newline();
    var utilMapIncludes = require_util_map_includes();
    var blockMsg = "Block collections are not allowed within flow collections";
    var isBlock = (token) => token && (token.type === "block-map" || token.type === "block-seq");
    function resolveFlowCollection({ composeNode, composeEmptyNode }, ctx, fc, onError, tag) {
      const isMap = fc.start.source === "{";
      const fcName = isMap ? "flow map" : "flow sequence";
      const NodeClass = tag?.nodeClass ?? (isMap ? YAMLMap.YAMLMap : YAMLSeq.YAMLSeq);
      const coll = new NodeClass(ctx.schema);
      coll.flow = true;
      const atRoot = ctx.atRoot;
      if (atRoot)
        ctx.atRoot = false;
      if (ctx.atKey)
        ctx.atKey = false;
      let offset = fc.offset + fc.start.source.length;
      for (let i = 0; i < fc.items.length; ++i) {
        const collItem = fc.items[i];
        const { start, key, sep, value } = collItem;
        const props = resolveProps.resolveProps(start, {
          flow: fcName,
          indicator: "explicit-key-ind",
          next: key ?? sep?.[0],
          offset,
          onError,
          parentIndent: fc.indent,
          startOnNewline: false
        });
        if (!props.found) {
          if (!props.anchor && !props.tag && !sep && !value) {
            if (i === 0 && props.comma)
              onError(props.comma, "UNEXPECTED_TOKEN", `Unexpected , in ${fcName}`);
            else if (i < fc.items.length - 1)
              onError(props.start, "UNEXPECTED_TOKEN", `Unexpected empty item in ${fcName}`);
            if (props.comment) {
              if (coll.comment)
                coll.comment += "\n" + props.comment;
              else
                coll.comment = props.comment;
            }
            offset = props.end;
            continue;
          }
          if (!isMap && ctx.options.strict && utilContainsNewline.containsNewline(key))
            onError(
              key,
              // checked by containsNewline()
              "MULTILINE_IMPLICIT_KEY",
              "Implicit keys of flow sequence pairs need to be on a single line"
            );
        }
        if (i === 0) {
          if (props.comma)
            onError(props.comma, "UNEXPECTED_TOKEN", `Unexpected , in ${fcName}`);
        } else {
          if (!props.comma)
            onError(props.start, "MISSING_CHAR", `Missing , between ${fcName} items`);
          if (props.comment) {
            let prevItemComment = "";
            loop: for (const st of start) {
              switch (st.type) {
                case "comma":
                case "space":
                  break;
                case "comment":
                  prevItemComment = st.source.substring(1);
                  break loop;
                default:
                  break loop;
              }
            }
            if (prevItemComment) {
              let prev = coll.items[coll.items.length - 1];
              if (identity.isPair(prev))
                prev = prev.value ?? prev.key;
              if (prev.comment)
                prev.comment += "\n" + prevItemComment;
              else
                prev.comment = prevItemComment;
              props.comment = props.comment.substring(prevItemComment.length + 1);
            }
          }
        }
        if (!isMap && !sep && !props.found) {
          const valueNode = value ? composeNode(ctx, value, props, onError) : composeEmptyNode(ctx, props.end, sep, null, props, onError);
          coll.items.push(valueNode);
          offset = valueNode.range[2];
          if (isBlock(value))
            onError(valueNode.range, "BLOCK_IN_FLOW", blockMsg);
        } else {
          ctx.atKey = true;
          const keyStart = props.end;
          const keyNode = key ? composeNode(ctx, key, props, onError) : composeEmptyNode(ctx, keyStart, start, null, props, onError);
          if (isBlock(key))
            onError(keyNode.range, "BLOCK_IN_FLOW", blockMsg);
          ctx.atKey = false;
          const valueProps = resolveProps.resolveProps(sep ?? [], {
            flow: fcName,
            indicator: "map-value-ind",
            next: value,
            offset: keyNode.range[2],
            onError,
            parentIndent: fc.indent,
            startOnNewline: false
          });
          if (valueProps.found) {
            if (!isMap && !props.found && ctx.options.strict) {
              if (sep)
                for (const st of sep) {
                  if (st === valueProps.found)
                    break;
                  if (st.type === "newline") {
                    onError(st, "MULTILINE_IMPLICIT_KEY", "Implicit keys of flow sequence pairs need to be on a single line");
                    break;
                  }
                }
              if (props.start < valueProps.found.offset - 1024)
                onError(valueProps.found, "KEY_OVER_1024_CHARS", "The : indicator must be at most 1024 chars after the start of an implicit flow sequence key");
            }
          } else if (value) {
            if ("source" in value && value.source?.[0] === ":")
              onError(value, "MISSING_CHAR", `Missing space after : in ${fcName}`);
            else
              onError(valueProps.start, "MISSING_CHAR", `Missing , or : between ${fcName} items`);
          }
          const valueNode = value ? composeNode(ctx, value, valueProps, onError) : valueProps.found ? composeEmptyNode(ctx, valueProps.end, sep, null, valueProps, onError) : null;
          if (valueNode) {
            if (isBlock(value))
              onError(valueNode.range, "BLOCK_IN_FLOW", blockMsg);
          } else if (valueProps.comment) {
            if (keyNode.comment)
              keyNode.comment += "\n" + valueProps.comment;
            else
              keyNode.comment = valueProps.comment;
          }
          const pair = new Pair.Pair(keyNode, valueNode);
          if (ctx.options.keepSourceTokens)
            pair.srcToken = collItem;
          if (isMap) {
            const map = coll;
            if (utilMapIncludes.mapIncludes(ctx, map.items, keyNode))
              onError(keyStart, "DUPLICATE_KEY", "Map keys must be unique");
            map.items.push(pair);
          } else {
            const map = new YAMLMap.YAMLMap(ctx.schema);
            map.flow = true;
            map.items.push(pair);
            const endRange = (valueNode ?? keyNode).range;
            map.range = [keyNode.range[0], endRange[1], endRange[2]];
            coll.items.push(map);
          }
          offset = valueNode ? valueNode.range[2] : valueProps.end;
        }
      }
      const expectedEnd = isMap ? "}" : "]";
      const [ce, ...ee] = fc.end;
      let cePos = offset;
      if (ce?.source === expectedEnd)
        cePos = ce.offset + ce.source.length;
      else {
        const name = fcName[0].toUpperCase() + fcName.substring(1);
        const msg = atRoot ? `${name} must end with a ${expectedEnd}` : `${name} in block collection must be sufficiently indented and end with a ${expectedEnd}`;
        onError(offset, atRoot ? "MISSING_CHAR" : "BAD_INDENT", msg);
        if (ce && ce.source.length !== 1)
          ee.unshift(ce);
      }
      if (ee.length > 0) {
        const end = resolveEnd.resolveEnd(ee, cePos, ctx.options.strict, onError);
        if (end.comment) {
          if (coll.comment)
            coll.comment += "\n" + end.comment;
          else
            coll.comment = end.comment;
        }
        coll.range = [fc.offset, cePos, end.offset];
      } else {
        coll.range = [fc.offset, cePos, cePos];
      }
      return coll;
    }
    exports.resolveFlowCollection = resolveFlowCollection;
  }
});

// node_modules/yaml/dist/compose/compose-collection.js
var require_compose_collection = __commonJS({
  "node_modules/yaml/dist/compose/compose-collection.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Scalar = require_Scalar();
    var YAMLMap = require_YAMLMap();
    var YAMLSeq = require_YAMLSeq();
    var resolveBlockMap = require_resolve_block_map();
    var resolveBlockSeq = require_resolve_block_seq();
    var resolveFlowCollection = require_resolve_flow_collection();
    function resolveCollection(CN, ctx, token, onError, tagName, tag) {
      const coll = token.type === "block-map" ? resolveBlockMap.resolveBlockMap(CN, ctx, token, onError, tag) : token.type === "block-seq" ? resolveBlockSeq.resolveBlockSeq(CN, ctx, token, onError, tag) : resolveFlowCollection.resolveFlowCollection(CN, ctx, token, onError, tag);
      const Coll = coll.constructor;
      if (tagName === "!" || tagName === Coll.tagName) {
        coll.tag = Coll.tagName;
        return coll;
      }
      if (tagName)
        coll.tag = tagName;
      return coll;
    }
    function composeCollection(CN, ctx, token, props, onError) {
      const tagToken = props.tag;
      const tagName = !tagToken ? null : ctx.directives.tagName(tagToken.source, (msg) => onError(tagToken, "TAG_RESOLVE_FAILED", msg));
      if (token.type === "block-seq") {
        const { anchor, newlineAfterProp: nl } = props;
        const lastProp = anchor && tagToken ? anchor.offset > tagToken.offset ? anchor : tagToken : anchor ?? tagToken;
        if (lastProp && (!nl || nl.offset < lastProp.offset)) {
          const message = "Missing newline after block sequence props";
          onError(lastProp, "MISSING_CHAR", message);
        }
      }
      const expType = token.type === "block-map" ? "map" : token.type === "block-seq" ? "seq" : token.start.source === "{" ? "map" : "seq";
      if (!tagToken || !tagName || tagName === "!" || tagName === YAMLMap.YAMLMap.tagName && expType === "map" || tagName === YAMLSeq.YAMLSeq.tagName && expType === "seq") {
        return resolveCollection(CN, ctx, token, onError, tagName);
      }
      let tag = ctx.schema.tags.find((t) => t.tag === tagName && t.collection === expType);
      if (!tag) {
        const kt = ctx.schema.knownTags[tagName];
        if (kt?.collection === expType) {
          ctx.schema.tags.push(Object.assign({}, kt, { default: false }));
          tag = kt;
        } else {
          if (kt) {
            onError(tagToken, "BAD_COLLECTION_TYPE", `${kt.tag} used for ${expType} collection, but expects ${kt.collection ?? "scalar"}`, true);
          } else {
            onError(tagToken, "TAG_RESOLVE_FAILED", `Unresolved tag: ${tagName}`, true);
          }
          return resolveCollection(CN, ctx, token, onError, tagName);
        }
      }
      const coll = resolveCollection(CN, ctx, token, onError, tagName, tag);
      const res = tag.resolve?.(coll, (msg) => onError(tagToken, "TAG_RESOLVE_FAILED", msg), ctx.options) ?? coll;
      const node = identity.isNode(res) ? res : new Scalar.Scalar(res);
      node.range = coll.range;
      node.tag = tagName;
      if (tag?.format)
        node.format = tag.format;
      return node;
    }
    exports.composeCollection = composeCollection;
  }
});

// node_modules/yaml/dist/compose/resolve-block-scalar.js
var require_resolve_block_scalar = __commonJS({
  "node_modules/yaml/dist/compose/resolve-block-scalar.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    function resolveBlockScalar(ctx, scalar, onError) {
      const start = scalar.offset;
      const header = parseBlockScalarHeader(scalar, ctx.options.strict, onError);
      if (!header)
        return { value: "", type: null, comment: "", range: [start, start, start] };
      const type = header.mode === ">" ? Scalar.Scalar.BLOCK_FOLDED : Scalar.Scalar.BLOCK_LITERAL;
      const lines = scalar.source ? splitLines(scalar.source) : [];
      let chompStart = lines.length;
      for (let i = lines.length - 1; i >= 0; --i) {
        const content = lines[i][1];
        if (content === "" || content === "\r")
          chompStart = i;
        else
          break;
      }
      if (chompStart === 0) {
        const value2 = header.chomp === "+" && lines.length > 0 ? "\n".repeat(Math.max(1, lines.length - 1)) : "";
        let end2 = start + header.length;
        if (scalar.source)
          end2 += scalar.source.length;
        return { value: value2, type, comment: header.comment, range: [start, end2, end2] };
      }
      let trimIndent = scalar.indent + header.indent;
      let offset = scalar.offset + header.length;
      let contentStart = 0;
      for (let i = 0; i < chompStart; ++i) {
        const [indent, content] = lines[i];
        if (content === "" || content === "\r") {
          if (header.indent === 0 && indent.length > trimIndent)
            trimIndent = indent.length;
        } else {
          if (indent.length < trimIndent) {
            const message = "Block scalars with more-indented leading empty lines must use an explicit indentation indicator";
            onError(offset + indent.length, "MISSING_CHAR", message);
          }
          if (header.indent === 0)
            trimIndent = indent.length;
          contentStart = i;
          if (trimIndent === 0 && !ctx.atRoot) {
            const message = "Block scalar values in collections must be indented";
            onError(offset, "BAD_INDENT", message);
          }
          break;
        }
        offset += indent.length + content.length + 1;
      }
      for (let i = lines.length - 1; i >= chompStart; --i) {
        if (lines[i][0].length > trimIndent)
          chompStart = i + 1;
      }
      let value = "";
      let sep = "";
      let prevMoreIndented = false;
      for (let i = 0; i < contentStart; ++i)
        value += lines[i][0].slice(trimIndent) + "\n";
      for (let i = contentStart; i < chompStart; ++i) {
        let [indent, content] = lines[i];
        offset += indent.length + content.length + 1;
        const crlf = content[content.length - 1] === "\r";
        if (crlf)
          content = content.slice(0, -1);
        if (content && indent.length < trimIndent) {
          const src = header.indent ? "explicit indentation indicator" : "first line";
          const message = `Block scalar lines must not be less indented than their ${src}`;
          onError(offset - content.length - (crlf ? 2 : 1), "BAD_INDENT", message);
          indent = "";
        }
        if (type === Scalar.Scalar.BLOCK_LITERAL) {
          value += sep + indent.slice(trimIndent) + content;
          sep = "\n";
        } else if (indent.length > trimIndent || content[0] === "	") {
          if (sep === " ")
            sep = "\n";
          else if (!prevMoreIndented && sep === "\n")
            sep = "\n\n";
          value += sep + indent.slice(trimIndent) + content;
          sep = "\n";
          prevMoreIndented = true;
        } else if (content === "") {
          if (sep === "\n")
            value += "\n";
          else
            sep = "\n";
        } else {
          value += sep + content;
          sep = " ";
          prevMoreIndented = false;
        }
      }
      switch (header.chomp) {
        case "-":
          break;
        case "+":
          for (let i = chompStart; i < lines.length; ++i)
            value += "\n" + lines[i][0].slice(trimIndent);
          if (value[value.length - 1] !== "\n")
            value += "\n";
          break;
        default:
          value += "\n";
      }
      const end = start + header.length + scalar.source.length;
      return { value, type, comment: header.comment, range: [start, end, end] };
    }
    function parseBlockScalarHeader({ offset, props }, strict, onError) {
      if (props[0].type !== "block-scalar-header") {
        onError(props[0], "IMPOSSIBLE", "Block scalar header not found");
        return null;
      }
      const { source } = props[0];
      const mode = source[0];
      let indent = 0;
      let chomp = "";
      let error = -1;
      for (let i = 1; i < source.length; ++i) {
        const ch = source[i];
        if (!chomp && (ch === "-" || ch === "+"))
          chomp = ch;
        else {
          const n = Number(ch);
          if (!indent && n)
            indent = n;
          else if (error === -1)
            error = offset + i;
        }
      }
      if (error !== -1)
        onError(error, "UNEXPECTED_TOKEN", `Block scalar header includes extra characters: ${source}`);
      let hasSpace = false;
      let comment = "";
      let length = source.length;
      for (let i = 1; i < props.length; ++i) {
        const token = props[i];
        switch (token.type) {
          case "space":
            hasSpace = true;
          // fallthrough
          case "newline":
            length += token.source.length;
            break;
          case "comment":
            if (strict && !hasSpace) {
              const message = "Comments must be separated from other tokens by white space characters";
              onError(token, "MISSING_CHAR", message);
            }
            length += token.source.length;
            comment = token.source.substring(1);
            break;
          case "error":
            onError(token, "UNEXPECTED_TOKEN", token.message);
            length += token.source.length;
            break;
          /* istanbul ignore next should not happen */
          default: {
            const message = `Unexpected token in block scalar header: ${token.type}`;
            onError(token, "UNEXPECTED_TOKEN", message);
            const ts = token.source;
            if (ts && typeof ts === "string")
              length += ts.length;
          }
        }
      }
      return { mode, indent, chomp, comment, length };
    }
    function splitLines(source) {
      const split = source.split(/\n( *)/);
      const first = split[0];
      const m = first.match(/^( *)/);
      const line0 = m?.[1] ? [m[1], first.slice(m[1].length)] : ["", first];
      const lines = [line0];
      for (let i = 1; i < split.length; i += 2)
        lines.push([split[i], split[i + 1]]);
      return lines;
    }
    exports.resolveBlockScalar = resolveBlockScalar;
  }
});

// node_modules/yaml/dist/compose/resolve-flow-scalar.js
var require_resolve_flow_scalar = __commonJS({
  "node_modules/yaml/dist/compose/resolve-flow-scalar.js"(exports) {
    "use strict";
    var Scalar = require_Scalar();
    var resolveEnd = require_resolve_end();
    function resolveFlowScalar(scalar, strict, onError) {
      const { offset, type, source, end } = scalar;
      let _type;
      let value;
      const _onError = (rel, code, msg) => onError(offset + rel, code, msg);
      switch (type) {
        case "scalar":
          _type = Scalar.Scalar.PLAIN;
          value = plainValue(source, _onError);
          break;
        case "single-quoted-scalar":
          _type = Scalar.Scalar.QUOTE_SINGLE;
          value = singleQuotedValue(source, _onError);
          break;
        case "double-quoted-scalar":
          _type = Scalar.Scalar.QUOTE_DOUBLE;
          value = doubleQuotedValue(source, _onError);
          break;
        /* istanbul ignore next should not happen */
        default:
          onError(scalar, "UNEXPECTED_TOKEN", `Expected a flow scalar value, but found: ${type}`);
          return {
            value: "",
            type: null,
            comment: "",
            range: [offset, offset + source.length, offset + source.length]
          };
      }
      const valueEnd = offset + source.length;
      const re = resolveEnd.resolveEnd(end, valueEnd, strict, onError);
      return {
        value,
        type: _type,
        comment: re.comment,
        range: [offset, valueEnd, re.offset]
      };
    }
    function plainValue(source, onError) {
      let badChar = "";
      switch (source[0]) {
        /* istanbul ignore next should not happen */
        case "	":
          badChar = "a tab character";
          break;
        case ",":
          badChar = "flow indicator character ,";
          break;
        case "%":
          badChar = "directive indicator character %";
          break;
        case "|":
        case ">": {
          badChar = `block scalar indicator ${source[0]}`;
          break;
        }
        case "@":
        case "`": {
          badChar = `reserved character ${source[0]}`;
          break;
        }
      }
      if (badChar)
        onError(0, "BAD_SCALAR_START", `Plain value cannot start with ${badChar}`);
      return unfoldLines(source);
    }
    function singleQuotedValue(source, onError) {
      if (source[source.length - 1] !== "'" || source.length === 1)
        onError(source.length, "MISSING_CHAR", "Missing closing 'quote");
      return unfoldLines(source.slice(1, -1)).replace(/''/g, "'");
    }
    function unfoldLines(source) {
      const line = /(.*?)\r?\n/sy;
      let match = line.exec(source);
      if (!match)
        return source;
      let trimEnd, trimBoth;
      try {
        trimEnd = new RegExp("(?<![ 	])[ 	]+$");
        trimBoth = new RegExp("^[ 	]+|(?<![ 	])[ 	]+$", "g");
      } catch {
        trimEnd = /[ \t]+$/;
        trimBoth = /^[ \t]+|[ \t]+$/g;
      }
      let res = match[1].replace(trimEnd, "");
      let sep = " ";
      let pos = line.lastIndex;
      while (match = line.exec(source)) {
        const lm = match[1].replace(trimBoth, "");
        if (lm === "") {
          if (sep === "\n")
            res += sep;
          else
            sep = "\n";
        } else {
          res += sep + lm;
          sep = " ";
        }
        pos = line.lastIndex;
      }
      const last = /[ \t]*(.*)/sy;
      last.lastIndex = pos;
      match = last.exec(source);
      return res + sep + (match?.[1] ?? "");
    }
    function doubleQuotedValue(source, onError) {
      let res = "";
      for (let i = 1; i < source.length - 1; ++i) {
        const ch = source[i];
        if (ch === "\r" && source[i + 1] === "\n")
          continue;
        if (ch === "\n") {
          const { fold, offset } = foldNewline(source, i);
          res += fold;
          i = offset;
        } else if (ch === "\\") {
          let next = source[++i];
          const cc = escapeCodes[next];
          if (cc)
            res += cc;
          else if (next === "\n") {
            next = source[i + 1];
            while (next === " " || next === "	")
              next = source[++i + 1];
          } else if (next === "\r" && source[i + 1] === "\n") {
            next = source[++i + 1];
            while (next === " " || next === "	")
              next = source[++i + 1];
          } else if (next === "x" || next === "u" || next === "U") {
            const length = next === "x" ? 2 : next === "u" ? 4 : 8;
            res += parseCharCode(source, i + 1, length, onError);
            i += length;
          } else {
            const raw = source.substr(i - 1, 2);
            onError(i - 1, "BAD_DQ_ESCAPE", `Invalid escape sequence ${raw}`);
            res += raw;
          }
        } else if (ch === " " || ch === "	") {
          const wsStart = i;
          let next = source[i + 1];
          while (next === " " || next === "	")
            next = source[++i + 1];
          if (next !== "\n" && !(next === "\r" && source[i + 2] === "\n"))
            res += i > wsStart ? source.slice(wsStart, i + 1) : ch;
        } else {
          res += ch;
        }
      }
      if (source[source.length - 1] !== '"' || source.length === 1)
        onError(source.length, "MISSING_CHAR", 'Missing closing "quote');
      return res;
    }
    function foldNewline(source, offset) {
      let fold = "";
      let ch = source[offset + 1];
      while (ch === " " || ch === "	" || ch === "\n" || ch === "\r") {
        if (ch === "\r" && source[offset + 2] !== "\n")
          break;
        if (ch === "\n")
          fold += "\n";
        offset += 1;
        ch = source[offset + 1];
      }
      if (!fold)
        fold = " ";
      return { fold, offset };
    }
    var escapeCodes = {
      "0": "\0",
      // null character
      a: "\x07",
      // bell character
      b: "\b",
      // backspace
      e: "\x1B",
      // escape character
      f: "\f",
      // form feed
      n: "\n",
      // line feed
      r: "\r",
      // carriage return
      t: "	",
      // horizontal tab
      v: "\v",
      // vertical tab
      N: "\x85",
      // Unicode next line
      _: "\xA0",
      // Unicode non-breaking space
      L: "\u2028",
      // Unicode line separator
      P: "\u2029",
      // Unicode paragraph separator
      " ": " ",
      '"': '"',
      "/": "/",
      "\\": "\\",
      "	": "	"
    };
    function parseCharCode(source, offset, length, onError) {
      const cc = source.substr(offset, length);
      const ok = cc.length === length && /^[0-9a-fA-F]+$/.test(cc);
      const code = ok ? parseInt(cc, 16) : NaN;
      try {
        return String.fromCodePoint(code);
      } catch {
        const raw = source.substr(offset - 2, length + 2);
        onError(offset - 2, "BAD_DQ_ESCAPE", `Invalid escape sequence ${raw}`);
        return raw;
      }
    }
    exports.resolveFlowScalar = resolveFlowScalar;
  }
});

// node_modules/yaml/dist/compose/compose-scalar.js
var require_compose_scalar = __commonJS({
  "node_modules/yaml/dist/compose/compose-scalar.js"(exports) {
    "use strict";
    var identity = require_identity();
    var Scalar = require_Scalar();
    var resolveBlockScalar = require_resolve_block_scalar();
    var resolveFlowScalar = require_resolve_flow_scalar();
    function composeScalar(ctx, token, tagToken, onError) {
      const { value, type, comment, range } = token.type === "block-scalar" ? resolveBlockScalar.resolveBlockScalar(ctx, token, onError) : resolveFlowScalar.resolveFlowScalar(token, ctx.options.strict, onError);
      const tagName = tagToken ? ctx.directives.tagName(tagToken.source, (msg) => onError(tagToken, "TAG_RESOLVE_FAILED", msg)) : null;
      let tag;
      if (ctx.options.stringKeys && ctx.atKey) {
        tag = ctx.schema[identity.SCALAR];
      } else if (tagName)
        tag = findScalarTagByName(ctx.schema, value, tagName, tagToken, onError);
      else if (token.type === "scalar")
        tag = findScalarTagByTest(ctx, value, token, onError);
      else
        tag = ctx.schema[identity.SCALAR];
      let scalar;
      try {
        const res = tag.resolve(value, (msg) => onError(tagToken ?? token, "TAG_RESOLVE_FAILED", msg), ctx.options);
        scalar = identity.isScalar(res) ? res : new Scalar.Scalar(res);
      } catch (error) {
        const msg = error instanceof Error ? error.message : String(error);
        onError(tagToken ?? token, "TAG_RESOLVE_FAILED", msg);
        scalar = new Scalar.Scalar(value);
      }
      scalar.range = range;
      scalar.source = value;
      if (type)
        scalar.type = type;
      if (tagName)
        scalar.tag = tagName;
      if (tag.format)
        scalar.format = tag.format;
      if (comment)
        scalar.comment = comment;
      return scalar;
    }
    function findScalarTagByName(schema, value, tagName, tagToken, onError) {
      if (tagName === "!")
        return schema[identity.SCALAR];
      const matchWithTest = [];
      for (const tag of schema.tags) {
        if (!tag.collection && tag.tag === tagName) {
          if (tag.default && tag.test)
            matchWithTest.push(tag);
          else
            return tag;
        }
      }
      for (const tag of matchWithTest)
        if (tag.test?.test(value))
          return tag;
      const kt = schema.knownTags[tagName];
      if (kt && !kt.collection) {
        schema.tags.push(Object.assign({}, kt, { default: false, test: void 0 }));
        return kt;
      }
      onError(tagToken, "TAG_RESOLVE_FAILED", `Unresolved tag: ${tagName}`, tagName !== "tag:yaml.org,2002:str");
      return schema[identity.SCALAR];
    }
    function findScalarTagByTest({ atKey, directives, schema }, value, token, onError) {
      const tag = schema.tags.find((tag2) => (tag2.default === true || atKey && tag2.default === "key") && tag2.test?.test(value)) || schema[identity.SCALAR];
      if (schema.compat) {
        const compat = schema.compat.find((tag2) => tag2.default && tag2.test?.test(value)) ?? schema[identity.SCALAR];
        if (tag.tag !== compat.tag) {
          const ts = directives.tagString(tag.tag);
          const cs = directives.tagString(compat.tag);
          const msg = `Value may be parsed as either ${ts} or ${cs}`;
          onError(token, "TAG_RESOLVE_FAILED", msg, true);
        }
      }
      return tag;
    }
    exports.composeScalar = composeScalar;
  }
});

// node_modules/yaml/dist/compose/util-empty-scalar-position.js
var require_util_empty_scalar_position = __commonJS({
  "node_modules/yaml/dist/compose/util-empty-scalar-position.js"(exports) {
    "use strict";
    function emptyScalarPosition(offset, before, pos) {
      if (before) {
        pos ?? (pos = before.length);
        for (let i = pos - 1; i >= 0; --i) {
          let st = before[i];
          switch (st.type) {
            case "space":
            case "comment":
            case "newline":
              offset -= st.source.length;
              continue;
          }
          st = before[++i];
          while (st?.type === "space") {
            offset += st.source.length;
            st = before[++i];
          }
          break;
        }
      }
      return offset;
    }
    exports.emptyScalarPosition = emptyScalarPosition;
  }
});

// node_modules/yaml/dist/compose/compose-node.js
var require_compose_node = __commonJS({
  "node_modules/yaml/dist/compose/compose-node.js"(exports) {
    "use strict";
    var Alias = require_Alias();
    var identity = require_identity();
    var composeCollection = require_compose_collection();
    var composeScalar = require_compose_scalar();
    var resolveEnd = require_resolve_end();
    var utilEmptyScalarPosition = require_util_empty_scalar_position();
    var CN = { composeNode, composeEmptyNode };
    function composeNode(ctx, token, props, onError) {
      const atKey = ctx.atKey;
      const { spaceBefore, comment, anchor, tag } = props;
      let node;
      let isSrcToken = true;
      switch (token.type) {
        case "alias":
          node = composeAlias(ctx, token, onError);
          if (anchor || tag)
            onError(token, "ALIAS_PROPS", "An alias node must not specify any properties");
          break;
        case "scalar":
        case "single-quoted-scalar":
        case "double-quoted-scalar":
        case "block-scalar":
          node = composeScalar.composeScalar(ctx, token, tag, onError);
          if (anchor)
            node.anchor = anchor.source.substring(1);
          break;
        case "block-map":
        case "block-seq":
        case "flow-collection":
          try {
            node = composeCollection.composeCollection(CN, ctx, token, props, onError);
            if (anchor)
              node.anchor = anchor.source.substring(1);
          } catch (error) {
            const message = error instanceof Error ? error.message : String(error);
            onError(token, "RESOURCE_EXHAUSTION", message);
          }
          break;
        default: {
          const message = token.type === "error" ? token.message : `Unsupported token (type: ${token.type})`;
          onError(token, "UNEXPECTED_TOKEN", message);
          isSrcToken = false;
        }
      }
      node ?? (node = composeEmptyNode(ctx, token.offset, void 0, null, props, onError));
      if (anchor && node.anchor === "")
        onError(anchor, "BAD_ALIAS", "Anchor cannot be an empty string");
      if (atKey && ctx.options.stringKeys && (!identity.isScalar(node) || typeof node.value !== "string" || node.tag && node.tag !== "tag:yaml.org,2002:str")) {
        const msg = "With stringKeys, all keys must be strings";
        onError(tag ?? token, "NON_STRING_KEY", msg);
      }
      if (spaceBefore)
        node.spaceBefore = true;
      if (comment) {
        if (token.type === "scalar" && token.source === "")
          node.comment = comment;
        else
          node.commentBefore = comment;
      }
      if (ctx.options.keepSourceTokens && isSrcToken)
        node.srcToken = token;
      return node;
    }
    function composeEmptyNode(ctx, offset, before, pos, { spaceBefore, comment, anchor, tag, end }, onError) {
      const token = {
        type: "scalar",
        offset: utilEmptyScalarPosition.emptyScalarPosition(offset, before, pos),
        indent: -1,
        source: ""
      };
      const node = composeScalar.composeScalar(ctx, token, tag, onError);
      if (anchor) {
        node.anchor = anchor.source.substring(1);
        if (node.anchor === "")
          onError(anchor, "BAD_ALIAS", "Anchor cannot be an empty string");
      }
      if (spaceBefore)
        node.spaceBefore = true;
      if (comment) {
        node.comment = comment;
        node.range[2] = end;
      }
      return node;
    }
    function composeAlias({ options }, { offset, source, end }, onError) {
      const alias = new Alias.Alias(source.substring(1));
      if (alias.source === "")
        onError(offset, "BAD_ALIAS", "Alias cannot be an empty string");
      if (alias.source.endsWith(":"))
        onError(offset + source.length - 1, "BAD_ALIAS", "Alias ending in : is ambiguous", true);
      const valueEnd = offset + source.length;
      const re = resolveEnd.resolveEnd(end, valueEnd, options.strict, onError);
      alias.range = [offset, valueEnd, re.offset];
      if (re.comment)
        alias.comment = re.comment;
      return alias;
    }
    exports.composeEmptyNode = composeEmptyNode;
    exports.composeNode = composeNode;
  }
});

// node_modules/yaml/dist/compose/compose-doc.js
var require_compose_doc = __commonJS({
  "node_modules/yaml/dist/compose/compose-doc.js"(exports) {
    "use strict";
    var Document = require_Document();
    var composeNode = require_compose_node();
    var resolveEnd = require_resolve_end();
    var resolveProps = require_resolve_props();
    function composeDoc(options, directives, { offset, start, value, end }, onError) {
      const opts = Object.assign({ _directives: directives }, options);
      const doc = new Document.Document(void 0, opts);
      const ctx = {
        atKey: false,
        atRoot: true,
        directives: doc.directives,
        options: doc.options,
        schema: doc.schema
      };
      const props = resolveProps.resolveProps(start, {
        indicator: "doc-start",
        next: value ?? end?.[0],
        offset,
        onError,
        parentIndent: 0,
        startOnNewline: true
      });
      if (props.found) {
        doc.directives.docStart = true;
        if (value && (value.type === "block-map" || value.type === "block-seq") && !props.hasNewline)
          onError(props.end, "MISSING_CHAR", "Block collection cannot start on same line with directives-end marker");
      }
      doc.contents = value ? composeNode.composeNode(ctx, value, props, onError) : composeNode.composeEmptyNode(ctx, props.end, start, null, props, onError);
      const contentEnd = doc.contents.range[2];
      const re = resolveEnd.resolveEnd(end, contentEnd, false, onError);
      if (re.comment)
        doc.comment = re.comment;
      doc.range = [offset, contentEnd, re.offset];
      return doc;
    }
    exports.composeDoc = composeDoc;
  }
});

// node_modules/yaml/dist/compose/composer.js
var require_composer = __commonJS({
  "node_modules/yaml/dist/compose/composer.js"(exports) {
    "use strict";
    var node_process = __require("process");
    var directives = require_directives();
    var Document = require_Document();
    var errors = require_errors();
    var identity = require_identity();
    var composeDoc = require_compose_doc();
    var resolveEnd = require_resolve_end();
    function getErrorPos(src) {
      if (typeof src === "number")
        return [src, src + 1];
      if (Array.isArray(src))
        return src.length === 2 ? src : [src[0], src[1]];
      const { offset, source } = src;
      return [offset, offset + (typeof source === "string" ? source.length : 1)];
    }
    function parsePrelude(prelude) {
      let comment = "";
      let atComment = false;
      let afterEmptyLine = false;
      for (let i = 0; i < prelude.length; ++i) {
        const source = prelude[i];
        switch (source[0]) {
          case "#":
            comment += (comment === "" ? "" : afterEmptyLine ? "\n\n" : "\n") + (source.substring(1) || " ");
            atComment = true;
            afterEmptyLine = false;
            break;
          case "%":
            if (prelude[i + 1]?.[0] !== "#")
              i += 1;
            atComment = false;
            break;
          default:
            if (!atComment)
              afterEmptyLine = true;
            atComment = false;
        }
      }
      return { comment, afterEmptyLine };
    }
    var Composer = class {
      constructor(options = {}) {
        this.doc = null;
        this.atDirectives = false;
        this.prelude = [];
        this.errors = [];
        this.warnings = [];
        this.onError = (source, code, message, warning) => {
          const pos = getErrorPos(source);
          if (warning)
            this.warnings.push(new errors.YAMLWarning(pos, code, message));
          else
            this.errors.push(new errors.YAMLParseError(pos, code, message));
        };
        this.directives = new directives.Directives({ version: options.version || "1.2" });
        this.options = options;
      }
      decorate(doc, afterDoc) {
        const { comment, afterEmptyLine } = parsePrelude(this.prelude);
        if (comment) {
          const dc = doc.contents;
          if (afterDoc) {
            doc.comment = doc.comment ? `${doc.comment}
${comment}` : comment;
          } else if (afterEmptyLine || doc.directives.docStart || !dc) {
            doc.commentBefore = comment;
          } else if (identity.isCollection(dc) && !dc.flow && dc.items.length > 0) {
            let it = dc.items[0];
            if (identity.isPair(it))
              it = it.key;
            const cb = it.commentBefore;
            it.commentBefore = cb ? `${comment}
${cb}` : comment;
          } else {
            const cb = dc.commentBefore;
            dc.commentBefore = cb ? `${comment}
${cb}` : comment;
          }
        }
        if (afterDoc) {
          for (let i = 0; i < this.errors.length; ++i)
            doc.errors.push(this.errors[i]);
          for (let i = 0; i < this.warnings.length; ++i)
            doc.warnings.push(this.warnings[i]);
        } else {
          doc.errors = this.errors;
          doc.warnings = this.warnings;
        }
        this.prelude = [];
        this.errors = [];
        this.warnings = [];
      }
      /**
       * Current stream status information.
       *
       * Mostly useful at the end of input for an empty stream.
       */
      streamInfo() {
        return {
          comment: parsePrelude(this.prelude).comment,
          directives: this.directives,
          errors: this.errors,
          warnings: this.warnings
        };
      }
      /**
       * Compose tokens into documents.
       *
       * @param forceDoc - If the stream contains no document, still emit a final document including any comments and directives that would be applied to a subsequent document.
       * @param endOffset - Should be set if `forceDoc` is also set, to set the document range end and to indicate errors correctly.
       */
      *compose(tokens, forceDoc = false, endOffset = -1) {
        for (const token of tokens)
          yield* this.next(token);
        yield* this.end(forceDoc, endOffset);
      }
      /** Advance the composer by one CST token. */
      *next(token) {
        if (node_process.env.LOG_STREAM)
          console.dir(token, { depth: null });
        switch (token.type) {
          case "directive":
            this.directives.add(token.source, (offset, message, warning) => {
              const pos = getErrorPos(token);
              pos[0] += offset;
              this.onError(pos, "BAD_DIRECTIVE", message, warning);
            });
            this.prelude.push(token.source);
            this.atDirectives = true;
            break;
          case "document": {
            const doc = composeDoc.composeDoc(this.options, this.directives, token, this.onError);
            if (this.atDirectives && !doc.directives.docStart)
              this.onError(token, "MISSING_CHAR", "Missing directives-end/doc-start indicator line");
            this.decorate(doc, false);
            if (this.doc)
              yield this.doc;
            this.doc = doc;
            this.atDirectives = false;
            break;
          }
          case "byte-order-mark":
          case "space":
            break;
          case "comment":
          case "newline":
            this.prelude.push(token.source);
            break;
          case "error": {
            const msg = token.source ? `${token.message}: ${JSON.stringify(token.source)}` : token.message;
            const error = new errors.YAMLParseError(getErrorPos(token), "UNEXPECTED_TOKEN", msg);
            if (this.atDirectives || !this.doc)
              this.errors.push(error);
            else
              this.doc.errors.push(error);
            break;
          }
          case "doc-end": {
            if (!this.doc) {
              const msg = "Unexpected doc-end without preceding document";
              this.errors.push(new errors.YAMLParseError(getErrorPos(token), "UNEXPECTED_TOKEN", msg));
              break;
            }
            this.doc.directives.docEnd = true;
            const end = resolveEnd.resolveEnd(token.end, token.offset + token.source.length, this.doc.options.strict, this.onError);
            this.decorate(this.doc, true);
            if (end.comment) {
              const dc = this.doc.comment;
              this.doc.comment = dc ? `${dc}
${end.comment}` : end.comment;
            }
            this.doc.range[2] = end.offset;
            break;
          }
          default:
            this.errors.push(new errors.YAMLParseError(getErrorPos(token), "UNEXPECTED_TOKEN", `Unsupported token ${token.type}`));
        }
      }
      /**
       * Call at end of input to yield any remaining document.
       *
       * @param forceDoc - If the stream contains no document, still emit a final document including any comments and directives that would be applied to a subsequent document.
       * @param endOffset - Should be set if `forceDoc` is also set, to set the document range end and to indicate errors correctly.
       */
      *end(forceDoc = false, endOffset = -1) {
        if (this.doc) {
          this.decorate(this.doc, true);
          yield this.doc;
          this.doc = null;
        } else if (forceDoc) {
          const opts = Object.assign({ _directives: this.directives }, this.options);
          const doc = new Document.Document(void 0, opts);
          if (this.atDirectives)
            this.onError(endOffset, "MISSING_CHAR", "Missing directives-end indicator line");
          doc.range = [0, endOffset, endOffset];
          this.decorate(doc, false);
          yield doc;
        }
      }
    };
    exports.Composer = Composer;
  }
});

// node_modules/yaml/dist/parse/cst-scalar.js
var require_cst_scalar = __commonJS({
  "node_modules/yaml/dist/parse/cst-scalar.js"(exports) {
    "use strict";
    var resolveBlockScalar = require_resolve_block_scalar();
    var resolveFlowScalar = require_resolve_flow_scalar();
    var errors = require_errors();
    var stringifyString = require_stringifyString();
    function resolveAsScalar(token, strict = true, onError) {
      if (token) {
        const _onError = (pos, code, message) => {
          const offset = typeof pos === "number" ? pos : Array.isArray(pos) ? pos[0] : pos.offset;
          if (onError)
            onError(offset, code, message);
          else
            throw new errors.YAMLParseError([offset, offset + 1], code, message);
        };
        switch (token.type) {
          case "scalar":
          case "single-quoted-scalar":
          case "double-quoted-scalar":
            return resolveFlowScalar.resolveFlowScalar(token, strict, _onError);
          case "block-scalar":
            return resolveBlockScalar.resolveBlockScalar({ options: { strict } }, token, _onError);
        }
      }
      return null;
    }
    function createScalarToken(value, context) {
      const { implicitKey = false, indent, inFlow = false, offset = -1, type = "PLAIN" } = context;
      const source = stringifyString.stringifyString({ type, value }, {
        implicitKey,
        indent: indent > 0 ? " ".repeat(indent) : "",
        inFlow,
        options: { blockQuote: true, lineWidth: -1 }
      });
      const end = context.end ?? [
        { type: "newline", offset: -1, indent, source: "\n" }
      ];
      switch (source[0]) {
        case "|":
        case ">": {
          const he = source.indexOf("\n");
          const head = source.substring(0, he);
          const body = source.substring(he + 1) + "\n";
          const props = [
            { type: "block-scalar-header", offset, indent, source: head }
          ];
          if (!addEndtoBlockProps(props, end))
            props.push({ type: "newline", offset: -1, indent, source: "\n" });
          return { type: "block-scalar", offset, indent, props, source: body };
        }
        case '"':
          return { type: "double-quoted-scalar", offset, indent, source, end };
        case "'":
          return { type: "single-quoted-scalar", offset, indent, source, end };
        default:
          return { type: "scalar", offset, indent, source, end };
      }
    }
    function setScalarValue(token, value, context = {}) {
      let { afterKey = false, implicitKey = false, inFlow = false, type } = context;
      let indent = "indent" in token ? token.indent : null;
      if (afterKey && typeof indent === "number")
        indent += 2;
      if (!type)
        switch (token.type) {
          case "single-quoted-scalar":
            type = "QUOTE_SINGLE";
            break;
          case "double-quoted-scalar":
            type = "QUOTE_DOUBLE";
            break;
          case "block-scalar": {
            const header = token.props[0];
            if (header.type !== "block-scalar-header")
              throw new Error("Invalid block scalar header");
            type = header.source[0] === ">" ? "BLOCK_FOLDED" : "BLOCK_LITERAL";
            break;
          }
          default:
            type = "PLAIN";
        }
      const source = stringifyString.stringifyString({ type, value }, {
        implicitKey: implicitKey || indent === null,
        indent: indent !== null && indent > 0 ? " ".repeat(indent) : "",
        inFlow,
        options: { blockQuote: true, lineWidth: -1 }
      });
      switch (source[0]) {
        case "|":
        case ">":
          setBlockScalarValue(token, source);
          break;
        case '"':
          setFlowScalarValue(token, source, "double-quoted-scalar");
          break;
        case "'":
          setFlowScalarValue(token, source, "single-quoted-scalar");
          break;
        default:
          setFlowScalarValue(token, source, "scalar");
      }
    }
    function setBlockScalarValue(token, source) {
      const he = source.indexOf("\n");
      const head = source.substring(0, he);
      const body = source.substring(he + 1) + "\n";
      if (token.type === "block-scalar") {
        const header = token.props[0];
        if (header.type !== "block-scalar-header")
          throw new Error("Invalid block scalar header");
        header.source = head;
        token.source = body;
      } else {
        const { offset } = token;
        const indent = "indent" in token ? token.indent : -1;
        const props = [
          { type: "block-scalar-header", offset, indent, source: head }
        ];
        if (!addEndtoBlockProps(props, "end" in token ? token.end : void 0))
          props.push({ type: "newline", offset: -1, indent, source: "\n" });
        for (const key of Object.keys(token))
          if (key !== "type" && key !== "offset")
            delete token[key];
        Object.assign(token, { type: "block-scalar", indent, props, source: body });
      }
    }
    function addEndtoBlockProps(props, end) {
      if (end)
        for (const st of end)
          switch (st.type) {
            case "space":
            case "comment":
              props.push(st);
              break;
            case "newline":
              props.push(st);
              return true;
          }
      return false;
    }
    function setFlowScalarValue(token, source, type) {
      switch (token.type) {
        case "scalar":
        case "double-quoted-scalar":
        case "single-quoted-scalar":
          token.type = type;
          token.source = source;
          break;
        case "block-scalar": {
          const end = token.props.slice(1);
          let oa = source.length;
          if (token.props[0].type === "block-scalar-header")
            oa -= token.props[0].source.length;
          for (const tok of end)
            tok.offset += oa;
          delete token.props;
          Object.assign(token, { type, source, end });
          break;
        }
        case "block-map":
        case "block-seq": {
          const offset = token.offset + source.length;
          const nl = { type: "newline", offset, indent: token.indent, source: "\n" };
          delete token.items;
          Object.assign(token, { type, source, end: [nl] });
          break;
        }
        default: {
          const indent = "indent" in token ? token.indent : -1;
          const end = "end" in token && Array.isArray(token.end) ? token.end.filter((st) => st.type === "space" || st.type === "comment" || st.type === "newline") : [];
          for (const key of Object.keys(token))
            if (key !== "type" && key !== "offset")
              delete token[key];
          Object.assign(token, { type, indent, source, end });
        }
      }
    }
    exports.createScalarToken = createScalarToken;
    exports.resolveAsScalar = resolveAsScalar;
    exports.setScalarValue = setScalarValue;
  }
});

// node_modules/yaml/dist/parse/cst-stringify.js
var require_cst_stringify = __commonJS({
  "node_modules/yaml/dist/parse/cst-stringify.js"(exports) {
    "use strict";
    var stringify = (cst) => "type" in cst ? stringifyToken(cst) : stringifyItem(cst);
    function stringifyToken(token) {
      switch (token.type) {
        case "block-scalar": {
          let res = "";
          for (const tok of token.props)
            res += stringifyToken(tok);
          return res + token.source;
        }
        case "block-map":
        case "block-seq": {
          let res = "";
          for (const item of token.items)
            res += stringifyItem(item);
          return res;
        }
        case "flow-collection": {
          let res = token.start.source;
          for (const item of token.items)
            res += stringifyItem(item);
          for (const st of token.end)
            res += st.source;
          return res;
        }
        case "document": {
          let res = stringifyItem(token);
          if (token.end)
            for (const st of token.end)
              res += st.source;
          return res;
        }
        default: {
          let res = token.source;
          if ("end" in token && token.end)
            for (const st of token.end)
              res += st.source;
          return res;
        }
      }
    }
    function stringifyItem({ start, key, sep, value }) {
      let res = "";
      for (const st of start)
        res += st.source;
      if (key)
        res += stringifyToken(key);
      if (sep)
        for (const st of sep)
          res += st.source;
      if (value)
        res += stringifyToken(value);
      return res;
    }
    exports.stringify = stringify;
  }
});

// node_modules/yaml/dist/parse/cst-visit.js
var require_cst_visit = __commonJS({
  "node_modules/yaml/dist/parse/cst-visit.js"(exports) {
    "use strict";
    var BREAK = Symbol("break visit");
    var SKIP = Symbol("skip children");
    var REMOVE = Symbol("remove item");
    function visit(cst, visitor) {
      if ("type" in cst && cst.type === "document")
        cst = { start: cst.start, value: cst.value };
      _visit(Object.freeze([]), cst, visitor);
    }
    visit.BREAK = BREAK;
    visit.SKIP = SKIP;
    visit.REMOVE = REMOVE;
    visit.itemAtPath = (cst, path17) => {
      let item = cst;
      for (const [field, index] of path17) {
        const tok = item?.[field];
        if (tok && "items" in tok) {
          item = tok.items[index];
        } else
          return void 0;
      }
      return item;
    };
    visit.parentCollection = (cst, path17) => {
      const parent = visit.itemAtPath(cst, path17.slice(0, -1));
      const field = path17[path17.length - 1][0];
      const coll = parent?.[field];
      if (coll && "items" in coll)
        return coll;
      throw new Error("Parent collection not found");
    };
    function _visit(path17, item, visitor) {
      let ctrl = visitor(item, path17);
      if (typeof ctrl === "symbol")
        return ctrl;
      for (const field of ["key", "value"]) {
        const token = item[field];
        if (token && "items" in token) {
          for (let i = 0; i < token.items.length; ++i) {
            const ci = _visit(Object.freeze(path17.concat([[field, i]])), token.items[i], visitor);
            if (typeof ci === "number")
              i = ci - 1;
            else if (ci === BREAK)
              return BREAK;
            else if (ci === REMOVE) {
              token.items.splice(i, 1);
              i -= 1;
            }
          }
          if (typeof ctrl === "function" && field === "key")
            ctrl = ctrl(item, path17);
        }
      }
      return typeof ctrl === "function" ? ctrl(item, path17) : ctrl;
    }
    exports.visit = visit;
  }
});

// node_modules/yaml/dist/parse/cst.js
var require_cst = __commonJS({
  "node_modules/yaml/dist/parse/cst.js"(exports) {
    "use strict";
    var cstScalar = require_cst_scalar();
    var cstStringify = require_cst_stringify();
    var cstVisit = require_cst_visit();
    var BOM = "\uFEFF";
    var DOCUMENT = "";
    var FLOW_END = "";
    var SCALAR = "";
    var isCollection = (token) => !!token && "items" in token;
    var isScalar = (token) => !!token && (token.type === "scalar" || token.type === "single-quoted-scalar" || token.type === "double-quoted-scalar" || token.type === "block-scalar");
    function prettyToken(token) {
      switch (token) {
        case BOM:
          return "<BOM>";
        case DOCUMENT:
          return "<DOC>";
        case FLOW_END:
          return "<FLOW_END>";
        case SCALAR:
          return "<SCALAR>";
        default:
          return JSON.stringify(token);
      }
    }
    function tokenType(source) {
      switch (source) {
        case BOM:
          return "byte-order-mark";
        case DOCUMENT:
          return "doc-mode";
        case FLOW_END:
          return "flow-error-end";
        case SCALAR:
          return "scalar";
        case "---":
          return "doc-start";
        case "...":
          return "doc-end";
        case "":
        case "\n":
        case "\r\n":
          return "newline";
        case "-":
          return "seq-item-ind";
        case "?":
          return "explicit-key-ind";
        case ":":
          return "map-value-ind";
        case "{":
          return "flow-map-start";
        case "}":
          return "flow-map-end";
        case "[":
          return "flow-seq-start";
        case "]":
          return "flow-seq-end";
        case ",":
          return "comma";
      }
      switch (source[0]) {
        case " ":
        case "	":
          return "space";
        case "#":
          return "comment";
        case "%":
          return "directive-line";
        case "*":
          return "alias";
        case "&":
          return "anchor";
        case "!":
          return "tag";
        case "'":
          return "single-quoted-scalar";
        case '"':
          return "double-quoted-scalar";
        case "|":
        case ">":
          return "block-scalar-header";
      }
      return null;
    }
    exports.createScalarToken = cstScalar.createScalarToken;
    exports.resolveAsScalar = cstScalar.resolveAsScalar;
    exports.setScalarValue = cstScalar.setScalarValue;
    exports.stringify = cstStringify.stringify;
    exports.visit = cstVisit.visit;
    exports.BOM = BOM;
    exports.DOCUMENT = DOCUMENT;
    exports.FLOW_END = FLOW_END;
    exports.SCALAR = SCALAR;
    exports.isCollection = isCollection;
    exports.isScalar = isScalar;
    exports.prettyToken = prettyToken;
    exports.tokenType = tokenType;
  }
});

// node_modules/yaml/dist/parse/lexer.js
var require_lexer = __commonJS({
  "node_modules/yaml/dist/parse/lexer.js"(exports) {
    "use strict";
    var cst = require_cst();
    function isEmpty(ch) {
      switch (ch) {
        case void 0:
        case " ":
        case "\n":
        case "\r":
        case "	":
          return true;
        default:
          return false;
      }
    }
    var hexDigits = new Set("0123456789ABCDEFabcdef");
    var tagChars = new Set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-#;/?:@&=+$_.!~*'()");
    var flowIndicatorChars = new Set(",[]{}");
    var invalidAnchorChars = new Set(" ,[]{}\n\r	");
    var isNotAnchorChar = (ch) => !ch || invalidAnchorChars.has(ch);
    var Lexer = class {
      constructor() {
        this.atEnd = false;
        this.blockScalarIndent = -1;
        this.blockScalarKeep = false;
        this.buffer = "";
        this.flowKey = false;
        this.flowLevel = 0;
        this.indentNext = 0;
        this.indentValue = 0;
        this.lineEndPos = null;
        this.next = null;
        this.pos = 0;
      }
      /**
       * Generate YAML tokens from the `source` string. If `incomplete`,
       * a part of the last line may be left as a buffer for the next call.
       *
       * @returns A generator of lexical tokens
       */
      *lex(source, incomplete = false) {
        if (source) {
          if (typeof source !== "string")
            throw TypeError("source is not a string");
          this.buffer = this.buffer ? this.buffer + source : source;
          this.lineEndPos = null;
        }
        this.atEnd = !incomplete;
        let next = this.next ?? "stream";
        while (next && (incomplete || this.hasChars(1)))
          next = yield* this.parseNext(next);
      }
      atLineEnd() {
        let i = this.pos;
        let ch = this.buffer[i];
        while (ch === " " || ch === "	")
          ch = this.buffer[++i];
        if (!ch || ch === "#" || ch === "\n")
          return true;
        if (ch === "\r")
          return this.buffer[i + 1] === "\n";
        return false;
      }
      charAt(n) {
        return this.buffer[this.pos + n];
      }
      continueScalar(offset) {
        let ch = this.buffer[offset];
        if (this.indentNext > 0) {
          let indent = 0;
          while (ch === " ")
            ch = this.buffer[++indent + offset];
          if (ch === "\r") {
            const next = this.buffer[indent + offset + 1];
            if (next === "\n" || !next && !this.atEnd)
              return offset + indent + 1;
          }
          return ch === "\n" || indent >= this.indentNext || !ch && !this.atEnd ? offset + indent : -1;
        }
        if (ch === "-" || ch === ".") {
          const dt = this.buffer.substr(offset, 3);
          if ((dt === "---" || dt === "...") && isEmpty(this.buffer[offset + 3]))
            return -1;
        }
        return offset;
      }
      getLine() {
        let end = this.lineEndPos;
        if (typeof end !== "number" || end !== -1 && end < this.pos) {
          end = this.buffer.indexOf("\n", this.pos);
          this.lineEndPos = end;
        }
        if (end === -1)
          return this.atEnd ? this.buffer.substring(this.pos) : null;
        if (this.buffer[end - 1] === "\r")
          end -= 1;
        return this.buffer.substring(this.pos, end);
      }
      hasChars(n) {
        return this.pos + n <= this.buffer.length;
      }
      setNext(state) {
        this.buffer = this.buffer.substring(this.pos);
        this.pos = 0;
        this.lineEndPos = null;
        this.next = state;
        return null;
      }
      peek(n) {
        return this.buffer.substr(this.pos, n);
      }
      *parseNext(next) {
        switch (next) {
          case "stream":
            return yield* this.parseStream();
          case "line-start":
            return yield* this.parseLineStart();
          case "block-start":
            return yield* this.parseBlockStart();
          case "doc":
            return yield* this.parseDocument();
          case "flow":
            return yield* this.parseFlowCollection();
          case "quoted-scalar":
            return yield* this.parseQuotedScalar();
          case "block-scalar":
            return yield* this.parseBlockScalar();
          case "plain-scalar":
            return yield* this.parsePlainScalar();
        }
      }
      *parseStream() {
        let line = this.getLine();
        if (line === null)
          return this.setNext("stream");
        if (line[0] === cst.BOM) {
          yield* this.pushCount(1);
          line = line.substring(1);
        }
        if (line[0] === "%") {
          let dirEnd = line.length;
          let cs = line.indexOf("#");
          while (cs !== -1) {
            const ch = line[cs - 1];
            if (ch === " " || ch === "	") {
              dirEnd = cs - 1;
              break;
            } else {
              cs = line.indexOf("#", cs + 1);
            }
          }
          while (true) {
            const ch = line[dirEnd - 1];
            if (ch === " " || ch === "	")
              dirEnd -= 1;
            else
              break;
          }
          const n = (yield* this.pushCount(dirEnd)) + (yield* this.pushSpaces(true));
          yield* this.pushCount(line.length - n);
          this.pushNewline();
          return "stream";
        }
        if (this.atLineEnd()) {
          const sp = yield* this.pushSpaces(true);
          yield* this.pushCount(line.length - sp);
          yield* this.pushNewline();
          return "stream";
        }
        yield cst.DOCUMENT;
        return yield* this.parseLineStart();
      }
      *parseLineStart() {
        const ch = this.charAt(0);
        if (!ch && !this.atEnd)
          return this.setNext("line-start");
        if (ch === "-" || ch === ".") {
          if (!this.atEnd && !this.hasChars(4))
            return this.setNext("line-start");
          const s = this.peek(3);
          if ((s === "---" || s === "...") && isEmpty(this.charAt(3))) {
            yield* this.pushCount(3);
            this.indentValue = 0;
            this.indentNext = 0;
            return s === "---" ? "doc" : "stream";
          }
        }
        this.indentValue = yield* this.pushSpaces(false);
        if (this.indentNext > this.indentValue && !isEmpty(this.charAt(1)))
          this.indentNext = this.indentValue;
        return yield* this.parseBlockStart();
      }
      *parseBlockStart() {
        const [ch0, ch1] = this.peek(2);
        if (!ch1 && !this.atEnd)
          return this.setNext("block-start");
        if ((ch0 === "-" || ch0 === "?" || ch0 === ":") && isEmpty(ch1)) {
          const n = (yield* this.pushCount(1)) + (yield* this.pushSpaces(true));
          this.indentNext = this.indentValue + 1;
          this.indentValue += n;
          return "block-start";
        }
        return "doc";
      }
      *parseDocument() {
        yield* this.pushSpaces(true);
        const line = this.getLine();
        if (line === null)
          return this.setNext("doc");
        let n = yield* this.pushIndicators();
        switch (line[n]) {
          case "#":
            yield* this.pushCount(line.length - n);
          // fallthrough
          case void 0:
            yield* this.pushNewline();
            return yield* this.parseLineStart();
          case "{":
          case "[":
            yield* this.pushCount(1);
            this.flowKey = false;
            this.flowLevel = 1;
            return "flow";
          case "}":
          case "]":
            yield* this.pushCount(1);
            return "doc";
          case "*":
            yield* this.pushUntil(isNotAnchorChar);
            return "doc";
          case '"':
          case "'":
            return yield* this.parseQuotedScalar();
          case "|":
          case ">":
            n += yield* this.parseBlockScalarHeader();
            n += yield* this.pushSpaces(true);
            yield* this.pushCount(line.length - n);
            yield* this.pushNewline();
            return yield* this.parseBlockScalar();
          default:
            return yield* this.parsePlainScalar();
        }
      }
      *parseFlowCollection() {
        let nl, sp;
        let indent = -1;
        do {
          nl = yield* this.pushNewline();
          if (nl > 0) {
            sp = yield* this.pushSpaces(false);
            this.indentValue = indent = sp;
          } else {
            sp = 0;
          }
          sp += yield* this.pushSpaces(true);
        } while (nl + sp > 0);
        const line = this.getLine();
        if (line === null)
          return this.setNext("flow");
        if (indent !== -1 && indent < this.indentNext && line[0] !== "#" || indent === 0 && (line.startsWith("---") || line.startsWith("...")) && isEmpty(line[3])) {
          const atFlowEndMarker = indent === this.indentNext - 1 && this.flowLevel === 1 && (line[0] === "]" || line[0] === "}");
          if (!atFlowEndMarker) {
            this.flowLevel = 0;
            yield cst.FLOW_END;
            return yield* this.parseLineStart();
          }
        }
        let n = 0;
        while (line[n] === ",") {
          n += yield* this.pushCount(1);
          n += yield* this.pushSpaces(true);
          this.flowKey = false;
        }
        n += yield* this.pushIndicators();
        switch (line[n]) {
          case void 0:
            return "flow";
          case "#":
            yield* this.pushCount(line.length - n);
            return "flow";
          case "{":
          case "[":
            yield* this.pushCount(1);
            this.flowKey = false;
            this.flowLevel += 1;
            return "flow";
          case "}":
          case "]":
            yield* this.pushCount(1);
            this.flowKey = true;
            this.flowLevel -= 1;
            return this.flowLevel ? "flow" : "doc";
          case "*":
            yield* this.pushUntil(isNotAnchorChar);
            return "flow";
          case '"':
          case "'":
            this.flowKey = true;
            return yield* this.parseQuotedScalar();
          case ":": {
            const next = this.charAt(1);
            if (this.flowKey || isEmpty(next) || next === ",") {
              this.flowKey = false;
              yield* this.pushCount(1);
              yield* this.pushSpaces(true);
              return "flow";
            }
          }
          // fallthrough
          default:
            this.flowKey = false;
            return yield* this.parsePlainScalar();
        }
      }
      *parseQuotedScalar() {
        const quote = this.charAt(0);
        let end = this.buffer.indexOf(quote, this.pos + 1);
        if (quote === "'") {
          while (end !== -1 && this.buffer[end + 1] === "'")
            end = this.buffer.indexOf("'", end + 2);
        } else {
          while (end !== -1) {
            let n = 0;
            while (this.buffer[end - 1 - n] === "\\")
              n += 1;
            if (n % 2 === 0)
              break;
            end = this.buffer.indexOf('"', end + 1);
          }
        }
        const qb = this.buffer.substring(0, end);
        let nl = qb.indexOf("\n", this.pos);
        if (nl !== -1) {
          while (nl !== -1) {
            const cs = this.continueScalar(nl + 1);
            if (cs === -1)
              break;
            nl = qb.indexOf("\n", cs);
          }
          if (nl !== -1) {
            end = nl - (qb[nl - 1] === "\r" ? 2 : 1);
          }
        }
        if (end === -1) {
          if (!this.atEnd)
            return this.setNext("quoted-scalar");
          end = this.buffer.length;
        }
        yield* this.pushToIndex(end + 1, false);
        return this.flowLevel ? "flow" : "doc";
      }
      *parseBlockScalarHeader() {
        this.blockScalarIndent = -1;
        this.blockScalarKeep = false;
        let i = this.pos;
        while (true) {
          const ch = this.buffer[++i];
          if (ch === "+")
            this.blockScalarKeep = true;
          else if (ch > "0" && ch <= "9")
            this.blockScalarIndent = Number(ch) - 1;
          else if (ch !== "-")
            break;
        }
        return yield* this.pushUntil((ch) => isEmpty(ch) || ch === "#");
      }
      *parseBlockScalar() {
        let nl = this.pos - 1;
        let indent = 0;
        let ch;
        loop: for (let i2 = this.pos; ch = this.buffer[i2]; ++i2) {
          switch (ch) {
            case " ":
              indent += 1;
              break;
            case "\n":
              nl = i2;
              indent = 0;
              break;
            case "\r": {
              const next = this.buffer[i2 + 1];
              if (!next && !this.atEnd)
                return this.setNext("block-scalar");
              if (next === "\n")
                break;
            }
            // fallthrough
            default:
              break loop;
          }
        }
        if (!ch && !this.atEnd)
          return this.setNext("block-scalar");
        if (indent >= this.indentNext) {
          if (this.blockScalarIndent === -1)
            this.indentNext = indent;
          else {
            this.indentNext = this.blockScalarIndent + (this.indentNext === 0 ? 1 : this.indentNext);
          }
          do {
            const cs = this.continueScalar(nl + 1);
            if (cs === -1)
              break;
            nl = this.buffer.indexOf("\n", cs);
          } while (nl !== -1);
          if (nl === -1) {
            if (!this.atEnd)
              return this.setNext("block-scalar");
            nl = this.buffer.length;
          }
        }
        let i = nl + 1;
        ch = this.buffer[i];
        while (ch === " ")
          ch = this.buffer[++i];
        if (ch === "	") {
          while (ch === "	" || ch === " " || ch === "\r" || ch === "\n")
            ch = this.buffer[++i];
          nl = i - 1;
        } else if (!this.blockScalarKeep) {
          do {
            let i2 = nl - 1;
            let ch2 = this.buffer[i2];
            if (ch2 === "\r")
              ch2 = this.buffer[--i2];
            const lastChar = i2;
            while (ch2 === " ")
              ch2 = this.buffer[--i2];
            if (ch2 === "\n" && i2 >= this.pos && i2 + 1 + indent > lastChar)
              nl = i2;
            else
              break;
          } while (true);
        }
        yield cst.SCALAR;
        yield* this.pushToIndex(nl + 1, true);
        return yield* this.parseLineStart();
      }
      *parsePlainScalar() {
        const inFlow = this.flowLevel > 0;
        let end = this.pos - 1;
        let i = this.pos - 1;
        let ch;
        while (ch = this.buffer[++i]) {
          if (ch === ":") {
            const next = this.buffer[i + 1];
            if (isEmpty(next) || inFlow && flowIndicatorChars.has(next))
              break;
            end = i;
          } else if (isEmpty(ch)) {
            let next = this.buffer[i + 1];
            if (ch === "\r") {
              if (next === "\n") {
                i += 1;
                ch = "\n";
                next = this.buffer[i + 1];
              } else
                end = i;
            }
            if (next === "#" || inFlow && flowIndicatorChars.has(next))
              break;
            if (ch === "\n") {
              const cs = this.continueScalar(i + 1);
              if (cs === -1)
                break;
              i = Math.max(i, cs - 2);
            }
          } else {
            if (inFlow && flowIndicatorChars.has(ch))
              break;
            end = i;
          }
        }
        if (!ch && !this.atEnd)
          return this.setNext("plain-scalar");
        yield cst.SCALAR;
        yield* this.pushToIndex(end + 1, true);
        return inFlow ? "flow" : "doc";
      }
      *pushCount(n) {
        if (n > 0) {
          yield this.buffer.substr(this.pos, n);
          this.pos += n;
          return n;
        }
        return 0;
      }
      *pushToIndex(i, allowEmpty) {
        const s = this.buffer.slice(this.pos, i);
        if (s) {
          yield s;
          this.pos += s.length;
          return s.length;
        } else if (allowEmpty)
          yield "";
        return 0;
      }
      *pushIndicators() {
        let n = 0;
        loop: while (true) {
          switch (this.charAt(0)) {
            case "!":
              n += yield* this.pushTag();
              n += yield* this.pushSpaces(true);
              continue loop;
            case "&":
              n += yield* this.pushUntil(isNotAnchorChar);
              n += yield* this.pushSpaces(true);
              continue loop;
            case "-":
            // this is an error
            case "?":
            // this is an error outside flow collections
            case ":": {
              const inFlow = this.flowLevel > 0;
              const ch1 = this.charAt(1);
              if (isEmpty(ch1) || inFlow && flowIndicatorChars.has(ch1)) {
                if (!inFlow)
                  this.indentNext = this.indentValue + 1;
                else if (this.flowKey)
                  this.flowKey = false;
                n += yield* this.pushCount(1);
                n += yield* this.pushSpaces(true);
                continue loop;
              }
            }
          }
          break loop;
        }
        return n;
      }
      *pushTag() {
        if (this.charAt(1) === "<") {
          let i = this.pos + 2;
          let ch = this.buffer[i];
          while (!isEmpty(ch) && ch !== ">")
            ch = this.buffer[++i];
          return yield* this.pushToIndex(ch === ">" ? i + 1 : i, false);
        } else {
          let i = this.pos + 1;
          let ch = this.buffer[i];
          while (ch) {
            if (tagChars.has(ch))
              ch = this.buffer[++i];
            else if (ch === "%" && hexDigits.has(this.buffer[i + 1]) && hexDigits.has(this.buffer[i + 2])) {
              ch = this.buffer[i += 3];
            } else
              break;
          }
          return yield* this.pushToIndex(i, false);
        }
      }
      *pushNewline() {
        const ch = this.buffer[this.pos];
        if (ch === "\n")
          return yield* this.pushCount(1);
        else if (ch === "\r" && this.charAt(1) === "\n")
          return yield* this.pushCount(2);
        else
          return 0;
      }
      *pushSpaces(allowTabs) {
        let i = this.pos - 1;
        let ch;
        do {
          ch = this.buffer[++i];
        } while (ch === " " || allowTabs && ch === "	");
        const n = i - this.pos;
        if (n > 0) {
          yield this.buffer.substr(this.pos, n);
          this.pos = i;
        }
        return n;
      }
      *pushUntil(test) {
        let i = this.pos;
        let ch = this.buffer[i];
        while (!test(ch))
          ch = this.buffer[++i];
        return yield* this.pushToIndex(i, false);
      }
    };
    exports.Lexer = Lexer;
  }
});

// node_modules/yaml/dist/parse/line-counter.js
var require_line_counter = __commonJS({
  "node_modules/yaml/dist/parse/line-counter.js"(exports) {
    "use strict";
    var LineCounter = class {
      constructor() {
        this.lineStarts = [];
        this.addNewLine = (offset) => this.lineStarts.push(offset);
        this.linePos = (offset) => {
          let low = 0;
          let high = this.lineStarts.length;
          while (low < high) {
            const mid = low + high >> 1;
            if (this.lineStarts[mid] < offset)
              low = mid + 1;
            else
              high = mid;
          }
          if (this.lineStarts[low] === offset)
            return { line: low + 1, col: 1 };
          if (low === 0)
            return { line: 0, col: offset };
          const start = this.lineStarts[low - 1];
          return { line: low, col: offset - start + 1 };
        };
      }
    };
    exports.LineCounter = LineCounter;
  }
});

// node_modules/yaml/dist/parse/parser.js
var require_parser = __commonJS({
  "node_modules/yaml/dist/parse/parser.js"(exports) {
    "use strict";
    var node_process = __require("process");
    var cst = require_cst();
    var lexer = require_lexer();
    function includesToken(list, type) {
      for (let i = 0; i < list.length; ++i)
        if (list[i].type === type)
          return true;
      return false;
    }
    function findNonEmptyIndex(list) {
      for (let i = 0; i < list.length; ++i) {
        switch (list[i].type) {
          case "space":
          case "comment":
          case "newline":
            break;
          default:
            return i;
        }
      }
      return -1;
    }
    function isFlowToken(token) {
      switch (token?.type) {
        case "alias":
        case "scalar":
        case "single-quoted-scalar":
        case "double-quoted-scalar":
        case "flow-collection":
          return true;
        default:
          return false;
      }
    }
    function getPrevProps(parent) {
      switch (parent.type) {
        case "document":
          return parent.start;
        case "block-map": {
          const it = parent.items[parent.items.length - 1];
          return it.sep ?? it.start;
        }
        case "block-seq":
          return parent.items[parent.items.length - 1].start;
        /* istanbul ignore next should not happen */
        default:
          return [];
      }
    }
    function getFirstKeyStartProps(prev) {
      if (prev.length === 0)
        return [];
      let i = prev.length;
      loop: while (--i >= 0) {
        switch (prev[i].type) {
          case "doc-start":
          case "explicit-key-ind":
          case "map-value-ind":
          case "seq-item-ind":
          case "newline":
            break loop;
        }
      }
      while (prev[++i]?.type === "space") {
      }
      return prev.splice(i, prev.length);
    }
    function arrayPushArray(target, source) {
      if (source.length < 1e5)
        Array.prototype.push.apply(target, source);
      else
        for (let i = 0; i < source.length; ++i)
          target.push(source[i]);
    }
    function fixFlowSeqItems(fc) {
      if (fc.start.type === "flow-seq-start") {
        for (const it of fc.items) {
          if (it.sep && !it.value && !includesToken(it.start, "explicit-key-ind") && !includesToken(it.sep, "map-value-ind")) {
            if (it.key)
              it.value = it.key;
            delete it.key;
            if (isFlowToken(it.value)) {
              if (it.value.end)
                arrayPushArray(it.value.end, it.sep);
              else
                it.value.end = it.sep;
            } else
              arrayPushArray(it.start, it.sep);
            delete it.sep;
          }
        }
      }
    }
    var Parser = class {
      /**
       * @param onNewLine - If defined, called separately with the start position of
       *   each new line (in `parse()`, including the start of input).
       */
      constructor(onNewLine) {
        this.atNewLine = true;
        this.atScalar = false;
        this.indent = 0;
        this.offset = 0;
        this.onKeyLine = false;
        this.stack = [];
        this.source = "";
        this.type = "";
        this.lexer = new lexer.Lexer();
        this.onNewLine = onNewLine;
      }
      /**
       * Parse `source` as a YAML stream.
       * If `incomplete`, a part of the last line may be left as a buffer for the next call.
       *
       * Errors are not thrown, but yielded as `{ type: 'error', message }` tokens.
       *
       * @returns A generator of tokens representing each directive, document, and other structure.
       */
      *parse(source, incomplete = false) {
        if (this.onNewLine && this.offset === 0)
          this.onNewLine(0);
        for (const lexeme of this.lexer.lex(source, incomplete))
          yield* this.next(lexeme);
        if (!incomplete)
          yield* this.end();
      }
      /**
       * Advance the parser by the `source` of one lexical token.
       */
      *next(source) {
        this.source = source;
        if (node_process.env.LOG_TOKENS)
          console.log("|", cst.prettyToken(source));
        if (this.atScalar) {
          this.atScalar = false;
          yield* this.step();
          this.offset += source.length;
          return;
        }
        const type = cst.tokenType(source);
        if (!type) {
          const message = `Not a YAML token: ${source}`;
          yield* this.pop({ type: "error", offset: this.offset, message, source });
          this.offset += source.length;
        } else if (type === "scalar") {
          this.atNewLine = false;
          this.atScalar = true;
          this.type = "scalar";
        } else {
          this.type = type;
          yield* this.step();
          switch (type) {
            case "newline":
              this.atNewLine = true;
              this.indent = 0;
              if (this.onNewLine)
                this.onNewLine(this.offset + source.length);
              break;
            case "space":
              if (this.atNewLine && source[0] === " ")
                this.indent += source.length;
              break;
            case "explicit-key-ind":
            case "map-value-ind":
            case "seq-item-ind":
              if (this.atNewLine)
                this.indent += source.length;
              break;
            case "doc-mode":
            case "flow-error-end":
              return;
            default:
              this.atNewLine = false;
          }
          this.offset += source.length;
        }
      }
      /** Call at end of input to push out any remaining constructions */
      *end() {
        while (this.stack.length > 0)
          yield* this.pop();
      }
      get sourceToken() {
        const st = {
          type: this.type,
          offset: this.offset,
          indent: this.indent,
          source: this.source
        };
        return st;
      }
      *step() {
        const top = this.peek(1);
        if (this.type === "doc-end" && top?.type !== "doc-end") {
          while (this.stack.length > 0)
            yield* this.pop();
          this.stack.push({
            type: "doc-end",
            offset: this.offset,
            source: this.source
          });
          return;
        }
        if (!top)
          return yield* this.stream();
        switch (top.type) {
          case "document":
            return yield* this.document(top);
          case "alias":
          case "scalar":
          case "single-quoted-scalar":
          case "double-quoted-scalar":
            return yield* this.scalar(top);
          case "block-scalar":
            return yield* this.blockScalar(top);
          case "block-map":
            return yield* this.blockMap(top);
          case "block-seq":
            return yield* this.blockSequence(top);
          case "flow-collection":
            return yield* this.flowCollection(top);
          case "doc-end":
            return yield* this.documentEnd(top);
        }
        yield* this.pop();
      }
      peek(n) {
        return this.stack[this.stack.length - n];
      }
      *pop(error) {
        const token = error ?? this.stack.pop();
        if (!token) {
          const message = "Tried to pop an empty stack";
          yield { type: "error", offset: this.offset, source: "", message };
        } else if (this.stack.length === 0) {
          yield token;
        } else {
          const top = this.peek(1);
          if (token.type === "block-scalar") {
            token.indent = "indent" in top ? top.indent : 0;
          } else if (token.type === "flow-collection" && top.type === "document") {
            token.indent = 0;
          }
          if (token.type === "flow-collection")
            fixFlowSeqItems(token);
          switch (top.type) {
            case "document":
              top.value = token;
              break;
            case "block-scalar":
              top.props.push(token);
              break;
            case "block-map": {
              const it = top.items[top.items.length - 1];
              if (it.value) {
                top.items.push({ start: [], key: token, sep: [] });
                this.onKeyLine = true;
                return;
              } else if (it.sep) {
                it.value = token;
              } else {
                Object.assign(it, { key: token, sep: [] });
                this.onKeyLine = !it.explicitKey;
                return;
              }
              break;
            }
            case "block-seq": {
              const it = top.items[top.items.length - 1];
              if (it.value)
                top.items.push({ start: [], value: token });
              else
                it.value = token;
              break;
            }
            case "flow-collection": {
              const it = top.items[top.items.length - 1];
              if (!it || it.value)
                top.items.push({ start: [], key: token, sep: [] });
              else if (it.sep)
                it.value = token;
              else
                Object.assign(it, { key: token, sep: [] });
              return;
            }
            /* istanbul ignore next should not happen */
            default:
              yield* this.pop();
              yield* this.pop(token);
          }
          if ((top.type === "document" || top.type === "block-map" || top.type === "block-seq") && (token.type === "block-map" || token.type === "block-seq")) {
            const last = token.items[token.items.length - 1];
            if (last && !last.sep && !last.value && last.start.length > 0 && findNonEmptyIndex(last.start) === -1 && (token.indent === 0 || last.start.every((st) => st.type !== "comment" || st.indent < token.indent))) {
              if (top.type === "document")
                top.end = last.start;
              else
                top.items.push({ start: last.start });
              token.items.splice(-1, 1);
            }
          }
        }
      }
      *stream() {
        switch (this.type) {
          case "directive-line":
            yield { type: "directive", offset: this.offset, source: this.source };
            return;
          case "byte-order-mark":
          case "space":
          case "comment":
          case "newline":
            yield this.sourceToken;
            return;
          case "doc-mode":
          case "doc-start": {
            const doc = {
              type: "document",
              offset: this.offset,
              start: []
            };
            if (this.type === "doc-start")
              doc.start.push(this.sourceToken);
            this.stack.push(doc);
            return;
          }
        }
        yield {
          type: "error",
          offset: this.offset,
          message: `Unexpected ${this.type} token in YAML stream`,
          source: this.source
        };
      }
      *document(doc) {
        if (doc.value)
          return yield* this.lineEnd(doc);
        switch (this.type) {
          case "doc-start": {
            if (findNonEmptyIndex(doc.start) !== -1) {
              yield* this.pop();
              yield* this.step();
            } else
              doc.start.push(this.sourceToken);
            return;
          }
          case "anchor":
          case "tag":
          case "space":
          case "comment":
          case "newline":
            doc.start.push(this.sourceToken);
            return;
        }
        const bv = this.startBlockValue(doc);
        if (bv)
          this.stack.push(bv);
        else {
          yield {
            type: "error",
            offset: this.offset,
            message: `Unexpected ${this.type} token in YAML document`,
            source: this.source
          };
        }
      }
      *scalar(scalar) {
        if (this.type === "map-value-ind") {
          const prev = getPrevProps(this.peek(2));
          const start = getFirstKeyStartProps(prev);
          let sep;
          if (scalar.end) {
            sep = scalar.end;
            sep.push(this.sourceToken);
            delete scalar.end;
          } else
            sep = [this.sourceToken];
          const map = {
            type: "block-map",
            offset: scalar.offset,
            indent: scalar.indent,
            items: [{ start, key: scalar, sep }]
          };
          this.onKeyLine = true;
          this.stack[this.stack.length - 1] = map;
        } else
          yield* this.lineEnd(scalar);
      }
      *blockScalar(scalar) {
        switch (this.type) {
          case "space":
          case "comment":
          case "newline":
            scalar.props.push(this.sourceToken);
            return;
          case "scalar":
            scalar.source = this.source;
            this.atNewLine = true;
            this.indent = 0;
            if (this.onNewLine) {
              let nl = this.source.indexOf("\n") + 1;
              while (nl !== 0) {
                this.onNewLine(this.offset + nl);
                nl = this.source.indexOf("\n", nl) + 1;
              }
            }
            yield* this.pop();
            break;
          /* istanbul ignore next should not happen */
          default:
            yield* this.pop();
            yield* this.step();
        }
      }
      *blockMap(map) {
        const it = map.items[map.items.length - 1];
        switch (this.type) {
          case "newline":
            this.onKeyLine = false;
            if (it.value) {
              const end = "end" in it.value ? it.value.end : void 0;
              const last = Array.isArray(end) ? end[end.length - 1] : void 0;
              if (last?.type === "comment")
                end?.push(this.sourceToken);
              else
                map.items.push({ start: [this.sourceToken] });
            } else if (it.sep) {
              it.sep.push(this.sourceToken);
            } else {
              it.start.push(this.sourceToken);
            }
            return;
          case "space":
          case "comment":
            if (it.value) {
              map.items.push({ start: [this.sourceToken] });
            } else if (it.sep) {
              it.sep.push(this.sourceToken);
            } else {
              if (this.atIndentedComment(it.start, map.indent)) {
                const prev = map.items[map.items.length - 2];
                const end = prev?.value?.end;
                if (Array.isArray(end)) {
                  arrayPushArray(end, it.start);
                  end.push(this.sourceToken);
                  map.items.pop();
                  return;
                }
              }
              it.start.push(this.sourceToken);
            }
            return;
        }
        if (this.indent >= map.indent) {
          const atMapIndent = !this.onKeyLine && this.indent === map.indent;
          const atNextItem = atMapIndent && (it.sep || it.explicitKey) && this.type !== "seq-item-ind";
          let start = [];
          if (atNextItem && it.sep && !it.value) {
            const nl = [];
            for (let i = 0; i < it.sep.length; ++i) {
              const st = it.sep[i];
              switch (st.type) {
                case "newline":
                  nl.push(i);
                  break;
                case "space":
                  break;
                case "comment":
                  if (st.indent > map.indent)
                    nl.length = 0;
                  break;
                default:
                  nl.length = 0;
              }
            }
            if (nl.length >= 2)
              start = it.sep.splice(nl[1]);
          }
          switch (this.type) {
            case "anchor":
            case "tag":
              if (atNextItem || it.value) {
                start.push(this.sourceToken);
                map.items.push({ start });
                this.onKeyLine = true;
              } else if (it.sep) {
                it.sep.push(this.sourceToken);
              } else {
                it.start.push(this.sourceToken);
              }
              return;
            case "explicit-key-ind":
              if (!it.sep && !it.explicitKey) {
                it.start.push(this.sourceToken);
                it.explicitKey = true;
              } else if (atNextItem || it.value) {
                start.push(this.sourceToken);
                map.items.push({ start, explicitKey: true });
              } else {
                this.stack.push({
                  type: "block-map",
                  offset: this.offset,
                  indent: this.indent,
                  items: [{ start: [this.sourceToken], explicitKey: true }]
                });
              }
              this.onKeyLine = true;
              return;
            case "map-value-ind":
              if (it.explicitKey) {
                if (!it.sep) {
                  if (includesToken(it.start, "newline")) {
                    Object.assign(it, { key: null, sep: [this.sourceToken] });
                  } else {
                    const start2 = getFirstKeyStartProps(it.start);
                    this.stack.push({
                      type: "block-map",
                      offset: this.offset,
                      indent: this.indent,
                      items: [{ start: start2, key: null, sep: [this.sourceToken] }]
                    });
                  }
                } else if (it.value) {
                  map.items.push({ start: [], key: null, sep: [this.sourceToken] });
                } else if (includesToken(it.sep, "map-value-ind")) {
                  this.stack.push({
                    type: "block-map",
                    offset: this.offset,
                    indent: this.indent,
                    items: [{ start, key: null, sep: [this.sourceToken] }]
                  });
                } else if (isFlowToken(it.key) && !includesToken(it.sep, "newline")) {
                  const start2 = getFirstKeyStartProps(it.start);
                  const key = it.key;
                  const sep = it.sep;
                  sep.push(this.sourceToken);
                  delete it.key;
                  delete it.sep;
                  this.stack.push({
                    type: "block-map",
                    offset: this.offset,
                    indent: this.indent,
                    items: [{ start: start2, key, sep }]
                  });
                } else if (start.length > 0) {
                  it.sep = it.sep.concat(start, this.sourceToken);
                } else {
                  it.sep.push(this.sourceToken);
                }
              } else {
                if (!it.sep) {
                  Object.assign(it, { key: null, sep: [this.sourceToken] });
                } else if (it.value || atNextItem) {
                  map.items.push({ start, key: null, sep: [this.sourceToken] });
                } else if (includesToken(it.sep, "map-value-ind")) {
                  this.stack.push({
                    type: "block-map",
                    offset: this.offset,
                    indent: this.indent,
                    items: [{ start: [], key: null, sep: [this.sourceToken] }]
                  });
                } else {
                  it.sep.push(this.sourceToken);
                }
              }
              this.onKeyLine = true;
              return;
            case "alias":
            case "scalar":
            case "single-quoted-scalar":
            case "double-quoted-scalar": {
              const fs17 = this.flowScalar(this.type);
              if (atNextItem || it.value) {
                map.items.push({ start, key: fs17, sep: [] });
                this.onKeyLine = true;
              } else if (it.sep) {
                this.stack.push(fs17);
              } else {
                Object.assign(it, { key: fs17, sep: [] });
                this.onKeyLine = true;
              }
              return;
            }
            default: {
              const bv = this.startBlockValue(map);
              if (bv) {
                if (bv.type === "block-seq") {
                  if (!it.explicitKey && it.sep && !includesToken(it.sep, "newline")) {
                    yield* this.pop({
                      type: "error",
                      offset: this.offset,
                      message: "Unexpected block-seq-ind on same line with key",
                      source: this.source
                    });
                    return;
                  }
                } else if (atMapIndent) {
                  map.items.push({ start });
                }
                this.stack.push(bv);
                return;
              }
            }
          }
        }
        yield* this.pop();
        yield* this.step();
      }
      *blockSequence(seq) {
        const it = seq.items[seq.items.length - 1];
        switch (this.type) {
          case "newline":
            if (it.value) {
              const end = "end" in it.value ? it.value.end : void 0;
              const last = Array.isArray(end) ? end[end.length - 1] : void 0;
              if (last?.type === "comment")
                end?.push(this.sourceToken);
              else
                seq.items.push({ start: [this.sourceToken] });
            } else
              it.start.push(this.sourceToken);
            return;
          case "space":
          case "comment":
            if (it.value)
              seq.items.push({ start: [this.sourceToken] });
            else {
              if (this.atIndentedComment(it.start, seq.indent)) {
                const prev = seq.items[seq.items.length - 2];
                const end = prev?.value?.end;
                if (Array.isArray(end)) {
                  arrayPushArray(end, it.start);
                  end.push(this.sourceToken);
                  seq.items.pop();
                  return;
                }
              }
              it.start.push(this.sourceToken);
            }
            return;
          case "anchor":
          case "tag":
            if (it.value || this.indent <= seq.indent)
              break;
            it.start.push(this.sourceToken);
            return;
          case "seq-item-ind":
            if (this.indent !== seq.indent)
              break;
            if (it.value || includesToken(it.start, "seq-item-ind"))
              seq.items.push({ start: [this.sourceToken] });
            else
              it.start.push(this.sourceToken);
            return;
        }
        if (this.indent > seq.indent) {
          const bv = this.startBlockValue(seq);
          if (bv) {
            this.stack.push(bv);
            return;
          }
        }
        yield* this.pop();
        yield* this.step();
      }
      *flowCollection(fc) {
        const it = fc.items[fc.items.length - 1];
        if (this.type === "flow-error-end") {
          let top;
          do {
            yield* this.pop();
            top = this.peek(1);
          } while (top?.type === "flow-collection");
        } else if (fc.end.length === 0) {
          switch (this.type) {
            case "comma":
            case "explicit-key-ind":
              if (!it || it.sep)
                fc.items.push({ start: [this.sourceToken] });
              else
                it.start.push(this.sourceToken);
              return;
            case "map-value-ind":
              if (!it || it.value)
                fc.items.push({ start: [], key: null, sep: [this.sourceToken] });
              else if (it.sep)
                it.sep.push(this.sourceToken);
              else
                Object.assign(it, { key: null, sep: [this.sourceToken] });
              return;
            case "space":
            case "comment":
            case "newline":
            case "anchor":
            case "tag":
              if (!it || it.value)
                fc.items.push({ start: [this.sourceToken] });
              else if (it.sep)
                it.sep.push(this.sourceToken);
              else
                it.start.push(this.sourceToken);
              return;
            case "alias":
            case "scalar":
            case "single-quoted-scalar":
            case "double-quoted-scalar": {
              const fs17 = this.flowScalar(this.type);
              if (!it || it.value)
                fc.items.push({ start: [], key: fs17, sep: [] });
              else if (it.sep)
                this.stack.push(fs17);
              else
                Object.assign(it, { key: fs17, sep: [] });
              return;
            }
            case "flow-map-end":
            case "flow-seq-end":
              fc.end.push(this.sourceToken);
              return;
          }
          const bv = this.startBlockValue(fc);
          if (bv)
            this.stack.push(bv);
          else {
            yield* this.pop();
            yield* this.step();
          }
        } else {
          const parent = this.peek(2);
          if (parent.type === "block-map" && (this.type === "map-value-ind" && parent.indent === fc.indent || this.type === "newline" && !parent.items[parent.items.length - 1].sep)) {
            yield* this.pop();
            yield* this.step();
          } else if (this.type === "map-value-ind" && parent.type !== "flow-collection") {
            const prev = getPrevProps(parent);
            const start = getFirstKeyStartProps(prev);
            fixFlowSeqItems(fc);
            const sep = fc.end.splice(1, fc.end.length);
            sep.push(this.sourceToken);
            const map = {
              type: "block-map",
              offset: fc.offset,
              indent: fc.indent,
              items: [{ start, key: fc, sep }]
            };
            this.onKeyLine = true;
            this.stack[this.stack.length - 1] = map;
          } else {
            yield* this.lineEnd(fc);
          }
        }
      }
      flowScalar(type) {
        if (this.onNewLine) {
          let nl = this.source.indexOf("\n") + 1;
          while (nl !== 0) {
            this.onNewLine(this.offset + nl);
            nl = this.source.indexOf("\n", nl) + 1;
          }
        }
        return {
          type,
          offset: this.offset,
          indent: this.indent,
          source: this.source
        };
      }
      startBlockValue(parent) {
        switch (this.type) {
          case "alias":
          case "scalar":
          case "single-quoted-scalar":
          case "double-quoted-scalar":
            return this.flowScalar(this.type);
          case "block-scalar-header":
            return {
              type: "block-scalar",
              offset: this.offset,
              indent: this.indent,
              props: [this.sourceToken],
              source: ""
            };
          case "flow-map-start":
          case "flow-seq-start":
            return {
              type: "flow-collection",
              offset: this.offset,
              indent: this.indent,
              start: this.sourceToken,
              items: [],
              end: []
            };
          case "seq-item-ind":
            return {
              type: "block-seq",
              offset: this.offset,
              indent: this.indent,
              items: [{ start: [this.sourceToken] }]
            };
          case "explicit-key-ind": {
            this.onKeyLine = true;
            const prev = getPrevProps(parent);
            const start = getFirstKeyStartProps(prev);
            start.push(this.sourceToken);
            return {
              type: "block-map",
              offset: this.offset,
              indent: this.indent,
              items: [{ start, explicitKey: true }]
            };
          }
          case "map-value-ind": {
            this.onKeyLine = true;
            const prev = getPrevProps(parent);
            const start = getFirstKeyStartProps(prev);
            return {
              type: "block-map",
              offset: this.offset,
              indent: this.indent,
              items: [{ start, key: null, sep: [this.sourceToken] }]
            };
          }
        }
        return null;
      }
      atIndentedComment(start, indent) {
        if (this.type !== "comment")
          return false;
        if (this.indent <= indent)
          return false;
        return start.every((st) => st.type === "newline" || st.type === "space");
      }
      *documentEnd(docEnd) {
        if (this.type !== "doc-mode") {
          if (docEnd.end)
            docEnd.end.push(this.sourceToken);
          else
            docEnd.end = [this.sourceToken];
          if (this.type === "newline")
            yield* this.pop();
        }
      }
      *lineEnd(token) {
        switch (this.type) {
          case "comma":
          case "doc-start":
          case "doc-end":
          case "flow-seq-end":
          case "flow-map-end":
          case "map-value-ind":
            yield* this.pop();
            yield* this.step();
            break;
          case "newline":
            this.onKeyLine = false;
          // fallthrough
          case "space":
          case "comment":
          default:
            if (token.end)
              token.end.push(this.sourceToken);
            else
              token.end = [this.sourceToken];
            if (this.type === "newline")
              yield* this.pop();
        }
      }
    };
    exports.Parser = Parser;
  }
});

// node_modules/yaml/dist/public-api.js
var require_public_api = __commonJS({
  "node_modules/yaml/dist/public-api.js"(exports) {
    "use strict";
    var composer = require_composer();
    var Document = require_Document();
    var errors = require_errors();
    var log = require_log();
    var identity = require_identity();
    var lineCounter = require_line_counter();
    var parser = require_parser();
    function parseOptions(options) {
      const prettyErrors = options.prettyErrors !== false;
      const lineCounter$1 = options.lineCounter || prettyErrors && new lineCounter.LineCounter() || null;
      return { lineCounter: lineCounter$1, prettyErrors };
    }
    function parseAllDocuments(source, options = {}) {
      const { lineCounter: lineCounter2, prettyErrors } = parseOptions(options);
      const parser$1 = new parser.Parser(lineCounter2?.addNewLine);
      const composer$1 = new composer.Composer(options);
      const docs = Array.from(composer$1.compose(parser$1.parse(source)));
      if (prettyErrors && lineCounter2)
        for (const doc of docs) {
          doc.errors.forEach(errors.prettifyError(source, lineCounter2));
          doc.warnings.forEach(errors.prettifyError(source, lineCounter2));
        }
      if (docs.length > 0)
        return docs;
      return Object.assign([], { empty: true }, composer$1.streamInfo());
    }
    function parseDocument(source, options = {}) {
      const { lineCounter: lineCounter2, prettyErrors } = parseOptions(options);
      const parser$1 = new parser.Parser(lineCounter2?.addNewLine);
      const composer$1 = new composer.Composer(options);
      let doc = null;
      for (const _doc of composer$1.compose(parser$1.parse(source), true, source.length)) {
        if (!doc)
          doc = _doc;
        else if (doc.options.logLevel !== "silent") {
          doc.errors.push(new errors.YAMLParseError(_doc.range.slice(0, 2), "MULTIPLE_DOCS", "Source contains multiple documents; please use YAML.parseAllDocuments()"));
          break;
        }
      }
      if (prettyErrors && lineCounter2) {
        doc.errors.forEach(errors.prettifyError(source, lineCounter2));
        doc.warnings.forEach(errors.prettifyError(source, lineCounter2));
      }
      return doc;
    }
    function parse(src, reviver, options) {
      let _reviver = void 0;
      if (typeof reviver === "function") {
        _reviver = reviver;
      } else if (options === void 0 && reviver && typeof reviver === "object") {
        options = reviver;
      }
      const doc = parseDocument(src, options);
      if (!doc)
        return null;
      doc.warnings.forEach((warning) => log.warn(doc.options.logLevel, warning));
      if (doc.errors.length > 0) {
        if (doc.options.logLevel !== "silent")
          throw doc.errors[0];
        else
          doc.errors = [];
      }
      return doc.toJS(Object.assign({ reviver: _reviver }, options));
    }
    function stringify(value, replacer, options) {
      let _replacer = null;
      if (typeof replacer === "function" || Array.isArray(replacer)) {
        _replacer = replacer;
      } else if (options === void 0 && replacer) {
        options = replacer;
      }
      if (typeof options === "string")
        options = options.length;
      if (typeof options === "number") {
        const indent = Math.round(options);
        options = indent < 1 ? void 0 : indent > 8 ? { indent: 8 } : { indent };
      }
      if (value === void 0) {
        const { keepUndefined } = options ?? replacer ?? {};
        if (!keepUndefined)
          return void 0;
      }
      if (identity.isDocument(value) && !_replacer)
        return value.toString(options);
      return new Document.Document(value, _replacer, options).toString(options);
    }
    exports.parse = parse;
    exports.parseAllDocuments = parseAllDocuments;
    exports.parseDocument = parseDocument;
    exports.stringify = stringify;
  }
});

// node_modules/yaml/dist/index.js
var require_dist = __commonJS({
  "node_modules/yaml/dist/index.js"(exports) {
    "use strict";
    var composer = require_composer();
    var Document = require_Document();
    var Schema = require_Schema();
    var errors = require_errors();
    var Alias = require_Alias();
    var identity = require_identity();
    var Pair = require_Pair();
    var Scalar = require_Scalar();
    var YAMLMap = require_YAMLMap();
    var YAMLSeq = require_YAMLSeq();
    var cst = require_cst();
    var lexer = require_lexer();
    var lineCounter = require_line_counter();
    var parser = require_parser();
    var publicApi = require_public_api();
    var visit = require_visit();
    exports.Composer = composer.Composer;
    exports.Document = Document.Document;
    exports.Schema = Schema.Schema;
    exports.YAMLError = errors.YAMLError;
    exports.YAMLParseError = errors.YAMLParseError;
    exports.YAMLWarning = errors.YAMLWarning;
    exports.Alias = Alias.Alias;
    exports.isAlias = identity.isAlias;
    exports.isCollection = identity.isCollection;
    exports.isDocument = identity.isDocument;
    exports.isMap = identity.isMap;
    exports.isNode = identity.isNode;
    exports.isPair = identity.isPair;
    exports.isScalar = identity.isScalar;
    exports.isSeq = identity.isSeq;
    exports.Pair = Pair.Pair;
    exports.Scalar = Scalar.Scalar;
    exports.YAMLMap = YAMLMap.YAMLMap;
    exports.YAMLSeq = YAMLSeq.YAMLSeq;
    exports.CST = cst;
    exports.Lexer = lexer.Lexer;
    exports.LineCounter = lineCounter.LineCounter;
    exports.Parser = parser.Parser;
    exports.parse = publicApi.parse;
    exports.parseAllDocuments = publicApi.parseAllDocuments;
    exports.parseDocument = publicApi.parseDocument;
    exports.stringify = publicApi.stringify;
    exports.visit = visit.visit;
    exports.visitAsync = visit.visitAsync;
  }
});

// src/cli.ts
import { parseArgs } from "node:util";

// src/core/workspace.ts
var import_yaml = __toESM(require_dist(), 1);
import crypto from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
var __filename = fileURLToPath(import.meta.url);
var __dirname = path.dirname(__filename);
function detectSkillDir() {
  const parent = path.resolve(__dirname, "..");
  if (fs.existsSync(path.join(parent, "SKILL.md"))) {
    return parent;
  }
  const repoSkill = path.resolve(parent, "assets", "skill-walker");
  if (fs.existsSync(path.join(repoSkill, "SKILL.md"))) {
    return repoSkill;
  }
  const grandParent = path.resolve(parent, "..");
  const grandSkill = path.resolve(grandParent, "assets", "skill-walker");
  if (fs.existsSync(path.join(grandSkill, "SKILL.md"))) {
    return grandSkill;
  }
  return parent;
}
var SKILL_DIR = detectSkillDir();
var BUNDLED_TEMPLATES_DIR = path.join(SKILL_DIR, "templates");
var _REPO_CANDIDATE = path.resolve(SKILL_DIR, "..", "..");
var _IN_REPO = fs.existsSync(path.join(_REPO_CANDIDATE, "assets", "skill-walker")) && fs.existsSync(path.join(_REPO_CANDIDATE, "walker.example.yaml"));
var ROOT_DIR = _IN_REPO ? _REPO_CANDIDATE : SKILL_DIR;
function buildPaths(homeDir) {
  const assetsDir = path.join(homeDir, "assets");
  let templateDir;
  if (isDir(path.join(assetsDir, "_template"))) {
    templateDir = path.join(assetsDir, "_template");
  } else if (isDir(path.join(BUNDLED_TEMPLATES_DIR, "asset"))) {
    templateDir = path.join(BUNDLED_TEMPLATES_DIR, "asset");
  } else {
    templateDir = path.join(ROOT_DIR, "assets", "_template");
  }
  const radarDir = path.join(homeDir, "radar");
  let radarQueriesPath;
  if (isFile(path.join(radarDir, "queries.yaml"))) {
    radarQueriesPath = path.join(radarDir, "queries.yaml");
  } else if (isFile(path.join(BUNDLED_TEMPLATES_DIR, "queries.yaml"))) {
    radarQueriesPath = path.join(BUNDLED_TEMPLATES_DIR, "queries.yaml");
  } else {
    radarQueriesPath = path.join(ROOT_DIR, "radar", "queries.example.yaml");
  }
  let configPath;
  if (isFile(path.join(homeDir, "walker.yaml"))) {
    configPath = path.join(homeDir, "walker.yaml");
  } else if (isFile(path.join(BUNDLED_TEMPLATES_DIR, "walker.yaml"))) {
    configPath = path.join(BUNDLED_TEMPLATES_DIR, "walker.yaml");
  } else {
    configPath = path.join(ROOT_DIR, "walker.example.yaml");
  }
  let pricingPath;
  if (isFile(path.join(homeDir, "pricing.yaml"))) {
    pricingPath = path.join(homeDir, "pricing.yaml");
  } else if (isFile(path.join(BUNDLED_TEMPLATES_DIR, "pricing.yaml"))) {
    pricingPath = path.join(BUNDLED_TEMPLATES_DIR, "pricing.yaml");
  } else {
    pricingPath = path.join(ROOT_DIR, "pricing.example.yaml");
  }
  return {
    homeDir,
    assetsDir,
    templateDir,
    radarDir,
    radarQueriesPath,
    radarInboxPath: path.join(radarDir, "inbox.md"),
    radarStatePath: path.join(radarDir, "state.json"),
    radarPatternsDir: path.join(radarDir, "patterns"),
    reportsDir: path.join(homeDir, "reports"),
    backupsDir: path.join(homeDir, "backups"),
    jobsDir: path.join(homeDir, "jobs"),
    configPath,
    pricingPath,
    walkStatePath: path.join(homeDir, "state.json")
  };
}
var paths = buildPaths(ROOT_DIR);
var VALID_CLIS = ["claude", "codex", "antigravity"];
var VALID_EFFORTS = ["none", "minimal", "low", "medium", "high", "xhigh", "max"];
function isDir(p) {
  try {
    return fs.statSync(p).isDirectory();
  } catch {
    return false;
  }
}
function isFile(p) {
  try {
    return fs.statSync(p).isFile();
  } catch {
    return false;
  }
}
function isSymlink(p) {
  try {
    return fs.lstatSync(p).isSymbolicLink();
  } catch {
    return false;
  }
}
function expandHome(p) {
  if (p === "~") return os.homedir();
  if (p.startsWith("~/") || p.startsWith("~\\")) {
    return path.join(os.homedir(), p.slice(2));
  }
  return p;
}
function isRelativeTo(child, parent) {
  const rel = path.relative(path.resolve(parent), path.resolve(child));
  return rel === "" || !rel.startsWith("..") && !path.isAbsolute(rel);
}
function resolveHomeDir(cliHome = "") {
  if (cliHome.trim()) {
    return path.resolve(expandHome(cliHome.trim()));
  }
  const envHome = (process.env.SKILL_WALKER_HOME ?? "").trim();
  if (envHome) {
    return path.resolve(expandHome(envHome));
  }
  const defaultPersonal = path.join(os.homedir(), ".skill-walker");
  if (isDir(defaultPersonal)) {
    return path.resolve(defaultPersonal);
  }
  if (_IN_REPO) {
    return path.resolve(_REPO_CANDIDATE);
  }
  return path.resolve(defaultPersonal);
}
function configureHome(homeDir) {
  paths = buildPaths(path.resolve(homeDir));
  return paths;
}
function yamlQuote(value) {
  const escaped = value.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\n/g, "\\n");
  return `"${escaped}"`;
}
function parseYamlMapping(filePath) {
  if (!isFile(filePath)) return {};
  try {
    const raw = fs.readFileSync(filePath, "utf-8");
    const parsed = import_yaml.default.parse(raw);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      return parsed;
    }
    return {};
  } catch {
    return {};
  }
}
function parseEvalCasesYaml(filePath) {
  if (!isFile(filePath)) return [];
  try {
    const raw = fs.readFileSync(filePath, "utf-8");
    const parsed = import_yaml.default.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item) => item && typeof item === "object" && !Array.isArray(item)).map((item) => {
      const out = {};
      for (const [k, v] of Object.entries(item)) {
        out[String(k)] = v === null || v === void 0 ? "" : String(v);
      }
      return out;
    });
  } catch {
    return [];
  }
}
function iterAssets() {
  if (!isDir(paths.assetsDir)) return [];
  return fs.readdirSync(paths.assetsDir, { withFileTypes: true }).filter((d) => d.isDirectory() && !d.name.startsWith("_")).map((d) => path.join(paths.assetsDir, d.name)).sort();
}
function resolveChampionPath(assetDir, meta) {
  const src = String(meta.source_path ?? "").trim();
  if (src) {
    let candidate = expandHome(src);
    if (!path.isAbsolute(candidate)) {
      candidate = path.resolve(ROOT_DIR, candidate);
    }
    if (isFile(candidate)) {
      try {
        return fs.realpathSync(candidate);
      } catch {
        return path.resolve(candidate);
      }
    }
  }
  const entryFile = String(meta.entry_file ?? "SKILL.md").trim() || "SKILL.md";
  const fallback = path.join(assetDir, entryFile);
  if (isFile(fallback)) {
    try {
      return fs.realpathSync(fallback);
    } catch {
      return path.resolve(fallback);
    }
  }
  return null;
}
function displayWidth(text) {
  let width = 0;
  for (const ch of text) {
    const cp = ch.codePointAt(0) ?? 0;
    if (cp >= 4352 && cp <= 4447 || cp >= 11904 && cp <= 42191 || cp >= 44032 && cp <= 55203 || cp >= 63744 && cp <= 64255 || cp >= 65040 && cp <= 65135 || cp >= 65280 && cp <= 65376 || cp >= 127744 && cp <= 129791) {
      width += 2;
    } else {
      width += 1;
    }
  }
  return width;
}
function padDisplay(text, width) {
  return text + " ".repeat(Math.max(0, width - displayWidth(text)));
}
function printTable(headers, rows) {
  const widths = headers.map((h) => displayWidth(h));
  for (const row of rows) {
    for (let i = 0; i < row.length; i++) {
      widths[i] = Math.max(widths[i] ?? 0, displayWidth(row[i] ?? ""));
    }
  }
  const line = (cells) => cells.map((c, i) => padDisplay(c ?? "", widths[i] ?? 0)).join("  ").trimEnd();
  console.log(line(headers));
  console.log(line(widths.map((w) => "-".repeat(w))));
  for (const row of rows) {
    console.log(line(row));
  }
}
function historyId() {
  const now = /* @__PURE__ */ new Date();
  const stamp = now.toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "");
  return `${stamp}-${crypto.randomUUID().replace(/-/g, "")}`;
}
function dashboardReport(report) {
  if (report.split !== "holdout") return report;
  const artifactCounts = { ...report.artifact_counts ?? {} };
  for (const row of report.details ?? []) {
    if (!row || typeof row !== "object" || !row.artifacts || typeof row.artifacts !== "object") continue;
    const key = String(row.candidate ?? "");
    artifactCounts[key] = (artifactCounts[key] ?? 0) + Object.keys(row.artifacts).length;
  }
  return { ...report, details: [], artifact_counts: artifactCounts };
}
function loadJsonState(filePath) {
  if (!isFile(filePath)) return {};
  try {
    const parsed = JSON.parse(fs.readFileSync(filePath, "utf-8"));
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}
function saveJsonState(filePath, data) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  fs.writeFileSync(filePath, JSON.stringify(data, null, 2) + "\n", "utf-8");
}
function writeJsonAtomically(filePath, data) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const tmp = `${filePath}.${process.pid}.${Date.now()}.tmp`;
  try {
    fs.writeFileSync(tmp, JSON.stringify(data, null, 2) + "\n", "utf-8");
    fs.renameSync(tmp, filePath);
  } finally {
    try {
      if (fs.existsSync(tmp)) fs.unlinkSync(tmp);
    } catch {
    }
  }
}
function writeHistory(kind, runId, data) {
  writeJsonAtomically(path.join(paths.reportsDir, "history", kind, `${runId}.json`), data);
}
function fileSha256(filePath) {
  if (!filePath || !isFile(filePath)) return "";
  return crypto.createHash("sha256").update(fs.readFileSync(filePath)).digest("hex");
}
function textSha256(text) {
  return crypto.createHash("sha256").update(text, "utf-8").digest("hex");
}
var WALKER_CMD = `node ${path.join(SKILL_DIR, "scripts", "walker.mjs")}`;

// src/pipelines/arena.ts
import crypto7 from "node:crypto";
import fs8 from "node:fs";
import path8 from "node:path";

// src/core/accounting.ts
function decodeAgyStream(events) {
  const finals = events.filter((e) => e.event === "result" && e.result && typeof e.result === "object").map((e) => e.result);
  if (finals.length === 0) return null;
  let result = finals[finals.length - 1];
  const status = String(result.status ?? "").toUpperCase();
  if (status && status !== "SUCCESS" && status !== "OK") {
    result = { ...result, is_error: true };
  }
  const initialized = events.some((e) => e.event === "init");
  const steps = events.filter((e) => e.event === "step_update" && e.step_update && typeof e.step_update === "object").map((e) => e.step_update);
  const knownNonTool = /* @__PURE__ */ new Set(["user_input", "agent_response"]);
  const traceValid = initialized && steps.length > 0 && steps.every((step) => knownNonTool.has(String(step.step_type ?? "")));
  const counters = {};
  if (traceValid && result.usage && typeof result.usage === "object") {
    counters.tool_calls = 0;
    counters.model_calls = finals.length;
  }
  return [result, counters];
}
function decodeStream(raw) {
  const events = [];
  for (const line of raw.split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed.startsWith("{")) continue;
    try {
      const obj = JSON.parse(trimmed);
      if (obj && typeof obj === "object" && !Array.isArray(obj)) {
        events.push(obj);
      }
    } catch {
    }
  }
  const finals = events.filter((e) => e.type === "result");
  if (finals.length === 0) {
    return decodeAgyStream(events);
  }
  const result = finals[finals.length - 1];
  const usage = result.usage;
  const initialized = events.some((e) => e.type === "system" && e.subtype === "init");
  const assistants = events.filter(
    (e) => e.type === "assistant" && e.message && typeof e.message === "object"
  );
  const tools = /* @__PURE__ */ new Set();
  let traceValid = initialized && assistants.length > 0;
  for (const event of assistants) {
    const content = event.message.content;
    if (!Array.isArray(content)) {
      traceValid = false;
      continue;
    }
    for (const item of content) {
      if (!item || typeof item !== "object") {
        traceValid = false;
        continue;
      }
      if (item.type === "tool_use" || item.type === "server_tool_use") {
        if (typeof item.id !== "string") {
          traceValid = false;
        } else {
          tools.add(item.id);
        }
      }
    }
  }
  const counters = {};
  if (traceValid && usage && typeof usage === "object") {
    counters.tool_calls = tools.size;
    counters.model_calls = finals.length;
  }
  return [result, counters];
}
function toInt(val) {
  const n = Number(val);
  if (!Number.isFinite(n)) return 0;
  return Math.max(0, Math.trunc(n));
}
function toFloat(val) {
  const n = Number(val);
  return Number.isFinite(n) ? n : 0;
}
function computeCostUsd(usage, modelName, pricing) {
  const directCost = toFloat(usage.cost_usd ?? 0);
  if (directCost > 0) return directCost;
  const target = (modelName || String(usage.model ?? "")).trim().toLowerCase();
  let entry = null;
  if (target) {
    for (const [key, val] of Object.entries(pricing)) {
      if (!val || typeof val !== "object") continue;
      if (key.toLowerCase() === target) {
        entry = val;
        break;
      }
    }
    if (!entry) {
      for (const [key, val] of Object.entries(pricing)) {
        if (!val || typeof val !== "object" || key === "default") continue;
        const k = key.toLowerCase();
        if (target.includes(k) || k.includes(target)) {
          entry = val;
          break;
        }
      }
    }
  }
  if (!entry) {
    entry = pricing.default && typeof pricing.default === "object" ? pricing.default : {};
  }
  const resolved = entry ?? {};
  const inRate = toFloat(resolved.input_per_1m ?? 2);
  const cachedRate = toFloat(resolved.cached_input_per_1m ?? 0.5);
  const outRate = toFloat(resolved.output_per_1m ?? 8);
  return (toInt(usage.input_tokens) * inRate + toInt(usage.cached_tokens) * cachedRate + toInt(usage.output_tokens) * outRate) / 1e6;
}

// src/core/budgets.ts
var DEFAULT_BUDGET_LIMITS = {
  timeout_sec: 120,
  max_input_tokens: 32e3,
  max_output_tokens: 4096,
  max_tool_calls: 8,
  max_model_calls: 1,
  max_output_bytes: 262144
};
var Budget = class _Budget {
  timeout_sec;
  max_input_tokens;
  max_output_tokens;
  max_tool_calls;
  max_model_calls;
  max_output_bytes;
  constructor(limits = {}) {
    this.timeout_sec = limits.timeout_sec ?? DEFAULT_BUDGET_LIMITS.timeout_sec;
    this.max_input_tokens = limits.max_input_tokens ?? DEFAULT_BUDGET_LIMITS.max_input_tokens;
    this.max_output_tokens = limits.max_output_tokens ?? DEFAULT_BUDGET_LIMITS.max_output_tokens;
    this.max_tool_calls = limits.max_tool_calls ?? DEFAULT_BUDGET_LIMITS.max_tool_calls;
    this.max_model_calls = limits.max_model_calls ?? DEFAULT_BUDGET_LIMITS.max_model_calls;
    this.max_output_bytes = limits.max_output_bytes ?? DEFAULT_BUDGET_LIMITS.max_output_bytes;
  }
  static fromMeta(meta) {
    const raw = meta.budget ?? {};
    if (typeof raw !== "object" || raw === null || Array.isArray(raw)) {
      throw new Error("budget must be a mapping");
    }
    const values = {};
    for (const [key, defVal] of Object.entries(DEFAULT_BUDGET_LIMITS)) {
      const original = key in raw ? raw[key] : key === "timeout_sec" && "timeout_sec" in meta ? meta.timeout_sec : defVal;
      if (typeof original === "boolean") {
        throw new Error(`Invalid budget ${key}`);
      }
      if (typeof original === "number" && !Number.isInteger(original)) {
        throw new Error(`Invalid budget ${key}`);
      }
      const parsed = typeof original === "string" ? Number(original) : original;
      if (!Number.isInteger(parsed)) {
        throw new Error(`Invalid budget ${key}`);
      }
      const minVal = key === "max_tool_calls" ? 0 : 1;
      if (parsed < minVal) {
        throw new Error(`Invalid budget ${key}`);
      }
      values[key] = parsed;
    }
    return new _Budget(values);
  }
  toLimits() {
    return {
      timeout_sec: this.timeout_sec,
      max_input_tokens: this.max_input_tokens,
      max_output_tokens: this.max_output_tokens,
      max_tool_calls: this.max_tool_calls,
      max_model_calls: this.max_model_calls,
      max_output_bytes: this.max_output_bytes
    };
  }
  check(usage, latency, output) {
    const reasons = [];
    if (usage.estimated !== false) {
      reasons.push("Token usage is estimated");
    }
    const fields = [
      ["input_tokens", this.max_input_tokens],
      ["output_tokens", this.max_output_tokens],
      ["tool_calls", this.max_tool_calls],
      ["model_calls", this.max_model_calls]
    ];
    for (const [field, cap] of fields) {
      const value = usage[field];
      if (typeof value !== "number" || !Number.isInteger(value) || value < 0) {
        reasons.push(`Unverified ${field}`);
      } else if (value > cap) {
        reasons.push(`${field} exceeds ${cap}`);
      }
    }
    if (latency > this.timeout_sec) {
      reasons.push("Time budget exceeded");
    }
    if (Buffer.byteLength(output, "utf-8") > this.max_output_bytes) {
      reasons.push("Output byte budget exceeded");
    }
    return {
      verified: reasons.length === 0,
      limits: this.toLimits(),
      reasons
    };
  }
};

// src/core/cache.ts
import crypto2 from "node:crypto";
import fs2 from "node:fs";
import path2 from "node:path";
function bundleDigest(files) {
  if (!files || Object.keys(files).length === 0) return "none";
  const h = crypto2.createHash("sha256");
  for (const rel of Object.keys(files).sort()) {
    h.update(rel, "utf-8");
    h.update(Buffer.from([0]));
    h.update(crypto2.createHash("sha256").update(files[rel]).digest());
    h.update(Buffer.from([0]));
  }
  return h.digest("hex");
}
function artifactsDigest(artifacts) {
  if (!artifacts || Object.keys(artifacts).length === 0) return "none";
  const h = crypto2.createHash("sha256");
  for (const name of Object.keys(artifacts).sort()) {
    const rec = artifacts[name];
    h.update(name, "utf-8");
    h.update(Buffer.from([0]));
    h.update(String(rec?.sha256 ?? ""), "utf-8");
    h.update(Buffer.from([0]));
  }
  return h.digest("hex");
}
function stableStringify(obj) {
  const sorted = {};
  for (const key of Object.keys(obj).sort()) {
    sorted[key] = obj[key];
  }
  return JSON.stringify(sorted);
}
function makeGenKey(params) {
  return textSha256(
    stableStringify({
      v: 1,
      cli: params.cliName,
      model: params.model,
      effort: params.effort,
      prompt_sha256: textSha256(params.prompt),
      bundle_sha256: bundleDigest(params.bundleFilesMap),
      case_id: params.caseId,
      case_input_sha256: textSha256(params.caseInput)
    })
  );
}
function makeJudgeKey(params) {
  return textSha256(
    stableStringify({
      v: 1,
      judge_cli: params.judgeCli,
      judge_model: params.judgeModel,
      judge_effort: params.judgeEffort,
      output_sha256: textSha256(params.output),
      expected_sha256: textSha256(params.expected),
      rubric_sha256: textSha256(params.rubric),
      artifacts_sha256: artifactsDigest(params.artifacts)
    })
  );
}
function artifactsValid(artifacts) {
  if (!artifacts) return true;
  for (const rec of Object.values(artifacts)) {
    if (!rec || typeof rec !== "object") return false;
    const pathStr = rec.path;
    const expectedSha = rec.sha256;
    if (!pathStr || !expectedSha) return false;
    if (!isFile(pathStr)) return false;
    const actual = crypto2.createHash("sha256").update(fs2.readFileSync(pathStr)).digest("hex");
    if (actual !== expectedSha) return false;
  }
  return true;
}
function loadCacheEntry(cacheDir, namespace, key, ttlDays = 14) {
  const filePath = path2.join(cacheDir, namespace, `${key}.json`);
  if (!isFile(filePath)) return null;
  if (ttlDays > 0) {
    const ageSec = (Date.now() - fs2.statSync(filePath).mtimeMs) / 1e3;
    if (ageSec > ttlDays * 86400) return null;
  }
  try {
    const data = JSON.parse(fs2.readFileSync(filePath, "utf-8"));
    return data && typeof data === "object" && !Array.isArray(data) ? data : null;
  } catch {
    return null;
  }
}
function saveCacheEntry(cacheDir, namespace, key, value) {
  const target = path2.join(cacheDir, namespace, `${key}.json`);
  fs2.mkdirSync(path2.dirname(target), { recursive: true });
  const tmp = `${target}.${process.hrtime.bigint()}.tmp`;
  fs2.writeFileSync(tmp, JSON.stringify(value), "utf-8");
  fs2.renameSync(tmp, target);
}

// src/core/contracts.ts
import crypto4 from "node:crypto";
import fs4 from "node:fs";
import path4 from "node:path";

// src/core/packages.ts
import crypto3 from "node:crypto";
import fs3 from "node:fs";
import path3 from "node:path";
var MANIFEST = "walker-package.json";
function safeName(name) {
  if (typeof name !== "string" || !name || name.includes("\\")) {
    throw new Error("Invalid package path");
  }
  const normalized = path3.posix.normalize(name);
  const parts = normalized.split("/");
  if (path3.posix.isAbsolute(name) || parts.includes("..") || normalized !== name) {
    throw new Error(`Invalid package path: ${name}`);
  }
  if (name !== "SKILL.md" && (parts[0] !== "scripts" && parts[0] !== "references" || parts.length < 2)) {
    throw new Error(`Only SKILL.md, scripts/ and references/ are package inputs: ${name}`);
  }
  return name;
}
function bundleFiles(entry) {
  const dir = path3.dirname(entry);
  const entryName = path3.basename(entry);
  const manifestPath = path3.join(dir, MANIFEST);
  if (!isFile(manifestPath)) {
    return { [entryName]: fs3.readFileSync(entry) };
  }
  if (isSymlink(manifestPath)) {
    throw new Error("Package manifest must not be a symlink");
  }
  const data = JSON.parse(fs3.readFileSync(manifestPath, "utf-8"));
  const names = data && typeof data === "object" ? data.files : null;
  if (!data || typeof data !== "object" || data.schema_version !== 1 || !Array.isArray(names) || names.length === 0 || !names.every((n) => typeof n === "string") || new Set(names).size !== names.length) {
    throw new Error("Invalid package manifest");
  }
  if (entryName !== "SKILL.md" || !names.includes("SKILL.md")) {
    throw new Error("Package entry must be SKILL.md");
  }
  const resolvedDir = fs3.existsSync(dir) ? fs3.realpathSync(dir) : dir;
  const result = {};
  for (const name of names) {
    safeName(name);
    const full = path3.join(dir, name);
    if (isSymlink(full) || !isRelativeTo(fs3.existsSync(full) ? fs3.realpathSync(full) : full, resolvedDir) || !isFile(full)) {
      throw new Error(`Invalid package file: ${name}`);
    }
    result[name] = fs3.readFileSync(full);
  }
  result[MANIFEST] = fs3.readFileSync(manifestPath);
  return result;
}
function bundleHashes(entry) {
  const files = bundleFiles(entry);
  const out = {};
  for (const [name, content] of Object.entries(files)) {
    out[name] = crypto3.createHash("sha256").update(content).digest("hex");
  }
  return out;
}
function writeGeneratedBundle(raw, destination) {
  const data = JSON.parse(raw);
  const files = data && typeof data === "object" ? data.files : null;
  if (!data || typeof data !== "object" || data.schema_version !== 1 || !files || typeof files !== "object" || Array.isArray(files) || !("SKILL.md" in files)) {
    throw new Error("Expected package JSON with schema_version=1 and files including SKILL.md");
  }
  const entries = Object.entries(files);
  if (entries.length > 64) {
    throw new Error("Package has too many files");
  }
  let totalBytes = 0;
  for (const [name, content] of entries) {
    safeName(name);
    if (typeof content !== "string" || !content.trim()) {
      throw new Error("Package files must have nonempty text contents");
    }
    totalBytes += Buffer.byteLength(content, "utf-8");
  }
  if (totalBytes > 1e6) {
    throw new Error("Package exceeds 1 MB");
  }
  if (fs3.existsSync(destination)) {
    throw new Error(`Destination already exists: ${destination}`);
  }
  fs3.mkdirSync(destination, { recursive: true });
  for (const [name, content] of entries) {
    const target = path3.join(destination, name);
    fs3.mkdirSync(path3.dirname(target), { recursive: true });
    fs3.writeFileSync(target, content, "utf-8");
  }
  fs3.writeFileSync(
    path3.join(destination, MANIFEST),
    JSON.stringify({ schema_version: 1, files: Object.keys(files).sort() }, null, 2) + "\n",
    "utf-8"
  );
  return path3.join(destination, "SKILL.md");
}
function installBundle(entry, target, backup) {
  if (path3.basename(target) !== "SKILL.md") {
    throw new Error("Package promotion requires a SKILL.md Champion entry");
  }
  const files = bundleFiles(entry);
  const previous = bundleFiles(target);
  const targetDir = path3.dirname(target);
  const names = Array.from(/* @__PURE__ */ new Set([...Object.keys(files), ...Object.keys(previous)]));
  const before = {};
  for (const name of names) {
    const dst = path3.join(targetDir, name);
    if (isSymlink(dst) || !isRelativeTo(dst, targetDir)) {
      throw new Error("Package destination escapes Champion directory");
    }
    if (fs3.existsSync(dst) && !isFile(dst)) {
      throw new Error("Package destination is not a file");
    }
    before[name] = fs3.existsSync(dst) ? fs3.readFileSync(dst) : null;
  }
  if (fs3.existsSync(backup)) {
    throw new Error(`Backup path already exists: ${backup}`);
  }
  fs3.mkdirSync(backup, { recursive: true });
  for (const [name, content] of Object.entries(before)) {
    if (content !== null) {
      const dst = path3.join(backup, name);
      fs3.mkdirSync(path3.dirname(dst), { recursive: true });
      fs3.writeFileSync(dst, content);
    }
  }
  fs3.writeFileSync(
    path3.join(backup, "restore.json"),
    JSON.stringify(
      {
        remove_on_restore: Object.entries(before).filter(([, v]) => v === null).map(([k]) => k)
      },
      null,
      2
    ),
    "utf-8"
  );
  try {
    const ordered = [...names].sort((a, b) => a === MANIFEST ? 1 : b === MANIFEST ? -1 : a.localeCompare(b));
    for (const name of ordered) {
      const dst = path3.join(targetDir, name);
      if (!(name in files)) {
        if (fs3.existsSync(dst)) fs3.unlinkSync(dst);
        continue;
      }
      fs3.mkdirSync(path3.dirname(dst), { recursive: true });
      const staged = `${dst}.${process.pid}.${Date.now()}.tmp`;
      try {
        fs3.writeFileSync(staged, files[name]);
        fs3.renameSync(staged, dst);
      } finally {
        if (fs3.existsSync(staged)) fs3.unlinkSync(staged);
      }
    }
  } catch (err) {
    for (const [name, content] of Object.entries(before)) {
      const dst = path3.join(targetDir, name);
      if (content === null) {
        if (fs3.existsSync(dst)) fs3.unlinkSync(dst);
      } else {
        fs3.mkdirSync(path3.dirname(dst), { recursive: true });
        fs3.writeFileSync(dst, content);
      }
    }
    throw err;
  }
}

// src/core/contracts.ts
var ContractError = class extends Error {
  constructor(message) {
    super(message);
    this.name = "ContractError";
  }
};
function sha256File(filePath) {
  return crypto4.createHash("sha256").update(fs4.readFileSync(filePath)).digest("hex");
}
function localFile(root, value) {
  if (typeof value !== "string" || !value || path4.isAbsolute(value)) {
    throw new ContractError("Expected a relative contract/evidence path");
  }
  const resolvedRoot = fs4.existsSync(root) ? fs4.realpathSync(root) : path4.resolve(root);
  const full = path4.resolve(resolvedRoot, value);
  const resolved = fs4.existsSync(full) ? fs4.realpathSync(full) : full;
  const parts = path4.relative(resolvedRoot, resolved).split(path4.sep);
  if (!isRelativeTo(resolved, resolvedRoot) || parts.includes("evals") || path4.basename(resolved) === "holdout.yaml") {
    throw new ContractError(`Forbidden contract/evidence path: ${value}`);
  }
  if (!isFile(resolved)) {
    throw new ContractError(`Missing contract/evidence file: ${value}`);
  }
  return resolved;
}
function loadContract(assetDir) {
  const reqPath = path4.join(assetDir, "requirements.json");
  try {
    const rawText = fs4.readFileSync(reqPath, "utf-8");
    const contract = JSON.parse(rawText);
    if (!contract || typeof contract !== "object" || contract.schema_version !== 1) {
      throw new ContractError("Unsupported contract schema");
    }
    if (contract.approved !== true || typeof contract.approved_by !== "string" || !contract.approved_by.trim()) {
      throw new ContractError("Contract needs human confirmation: approved=true and approved_by");
    }
    const requirements = contract.requirements;
    if (!Array.isArray(requirements) || requirements.length === 0) {
      throw new ContractError("Contract must contain required behaviors");
    }
    const ids = /* @__PURE__ */ new Set();
    for (const req of requirements) {
      if (!req || typeof req !== "object" || !/^[a-z0-9][a-z0-9_-]*$/.test(String(req.id ?? ""))) {
        throw new ContractError("Invalid requirement id");
      }
      if (ids.has(req.id) || typeof req.must !== "string" || !req.must.trim()) {
        throw new ContractError("Duplicate id or empty requirement");
      }
      ids.add(req.id);
      const patterns = req.declaration_patterns ?? [];
      if (!Array.isArray(patterns) || !patterns.every((p) => typeof p === "string" && p.length > 0)) {
        throw new ContractError("declaration_patterns must be a list of regular expressions");
      }
      for (const pattern of patterns) {
        new RegExp(pattern);
      }
    }
    const references = contract.references ?? [];
    if (!Array.isArray(references)) {
      throw new ContractError("references must be a list");
    }
    const chunks = [rawText];
    const refDir = path4.resolve(assetDir, "references");
    for (const ref of references) {
      const file = localFile(assetDir, ref);
      const firstPart = String(ref).split(/[\\/]/)[0];
      if (path4.extname(file) !== ".md" || !isRelativeTo(file, refDir) || firstPart !== "references") {
        throw new ContractError("Generation references must be standalone Markdown specifications under references/");
      }
      chunks.push(`## Reference: ${ref}
${fs4.readFileSync(file, "utf-8")}`);
    }
    return [contract, chunks.join("\n\n")];
  } catch (err) {
    if (err instanceof ContractError) throw err;
    throw new ContractError(`Invalid or missing requirements.json: ${err?.message ?? err}`);
  }
}
function snapshot(assetDir, candidate, champion) {
  const [contract] = loadContract(assetDir);
  const devPath = path4.join(assetDir, "evals", "dev.yaml");
  const refSha = {};
  for (const ref of contract.references ?? []) {
    refSha[ref] = sha256File(localFile(assetDir, ref));
  }
  return {
    candidate_sha256: sha256File(candidate),
    candidate_bundle_sha256: bundleHashes(candidate),
    champion_bundle_sha256: bundleHashes(champion),
    champion_sha256: sha256File(champion),
    meta_sha256: sha256File(path4.join(assetDir, "meta.yaml")),
    dev_sha256: isFile(devPath) ? sha256File(devPath) : "",
    contract_sha256: sha256File(path4.join(assetDir, "requirements.json")),
    reference_sha256: refSha
  };
}
function deepEqual(a, b) {
  if (a === b) return true;
  if (typeof a !== typeof b || a === null || b === null) return false;
  if (Array.isArray(a) || Array.isArray(b)) {
    if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
    return a.every((v, i) => deepEqual(v, b[i]));
  }
  if (typeof a === "object" && typeof b === "object") {
    const ka = Object.keys(a);
    const kb = Object.keys(b);
    if (ka.length !== kb.length) return false;
    return ka.every((k) => Object.prototype.hasOwnProperty.call(b, k) && deepEqual(a[k], b[k]));
  }
  return false;
}
function checkContract(assetDir, candidate, champion) {
  const result = {
    status: "UNVERIFIED",
    requirements: [],
    snapshot: {},
    review_sha256: "",
    reasons: []
  };
  try {
    const [contract] = loadContract(assetDir);
    result.snapshot = snapshot(assetDir, candidate, champion);
    const text = fs4.readFileSync(candidate, "utf-8");
    let review = null;
    const candKey = isFile(path4.join(path4.dirname(candidate), MANIFEST)) ? path4.basename(path4.dirname(candidate)) : path4.parse(candidate).name;
    const reviewPath = path4.join(assetDir, "verification", `${candKey}.json`);
    try {
      const raw = JSON.parse(fs4.readFileSync(reviewPath, "utf-8"));
      if (!raw || typeof raw !== "object" || !deepEqual(raw.snapshot, result.snapshot)) {
        throw new ContractError("Verification record is stale or has no matching input snapshot");
      }
      if (raw.schema_version !== 1 || typeof raw.reviewed_by !== "string" || !raw.reviewed_by.trim()) {
        throw new ContractError("Verification record needs reviewer provenance");
      }
      const entries = raw.requirements;
      const expected = new Set(contract.requirements.map((r) => r.id));
      const actualKeys = entries && typeof entries === "object" ? new Set(Object.keys(entries)) : /* @__PURE__ */ new Set();
      if (!entries || typeof entries !== "object" || actualKeys.size !== expected.size || ![...expected].every((id) => actualKeys.has(id))) {
        throw new ContractError("Verification record must cover every requirement exactly");
      }
      review = raw;
      result.review_sha256 = sha256File(reviewPath);
    } catch (err) {
      result.reasons.push(err?.message ?? String(err));
    }
    for (const req of contract.requirements) {
      const row = {
        id: req.id,
        must: req.must,
        status: "UNVERIFIED",
        reason: "Actual behavior / artifacts have not been verified"
      };
      const missing = (req.declaration_patterns ?? []).filter(
        (p) => !new RegExp(p, "im").test(text)
      );
      if (missing.length > 0) {
        row.status = "FAIL";
        row.reason = "Required declaration missing (coverage check, not a semantic proof)";
        row.missing_patterns = missing;
      } else if (review) {
        const entry = review.requirements[req.id];
        try {
          if (!entry || typeof entry !== "object" || !["PASS", "FAIL", "UNVERIFIED"].includes(entry.status)) {
            throw new ContractError("Invalid verification result");
          }
          if (typeof entry.reason !== "string" || !entry.reason.trim()) {
            throw new ContractError("Verification needs a reason");
          }
          const evidence = entry.evidence;
          if (!evidence || typeof evidence !== "object" || Object.keys(evidence).length === 0) {
            throw new ContractError("Verification needs hashed evidence files");
          }
          for (const [file, digest] of Object.entries(evidence)) {
            if (typeof digest !== "string" || sha256File(localFile(assetDir, file)) !== digest) {
              throw new ContractError(`Evidence changed: ${file}`);
            }
          }
          row.status = entry.status;
          row.reason = entry.reason;
          row.evidence = evidence;
        } catch (err) {
          row.reason = err?.message ?? String(err);
        }
      }
      result.requirements.push(row);
    }
    const statuses = new Set(result.requirements.map((r) => r.status));
    result.status = statuses.has("FAIL") ? "FAIL" : statuses.has("UNVERIFIED") ? "UNVERIFIED" : "PASS";
  } catch (err) {
    result.reasons.push(err?.message ?? String(err));
  }
  return result;
}
function promotionGate(contractCheck, summary, champion, split) {
  const gate = {
    ...contractCheck,
    eligible: false,
    reasons: [...contractCheck.reasons ?? []]
  };
  if (contractCheck.status !== "PASS") {
    gate.reasons.push(`Contract ${contractCheck.status}: all required behaviors need verified PASS evidence`);
  }
  if (!summary || summary.budget_verified !== true) {
    gate.reasons.push("Measured token/tool/model-call budgets must be verified");
  }
  if (champion && champion.budget_verified !== true) {
    gate.reasons.push("Champion budget accounting must also be verified");
  }
  if (summary && champion && !deepEqual(summary.budget_limits, champion.budget_limits)) {
    gate.reasons.push("Champion and candidate budget limits differ");
  }
  if (split !== "holdout") {
    gate.reasons.push("Fresh holdout Arena is required for promotion");
  }
  if (!summary || (summary.total ?? 0) <= 0 || summary.passed !== summary.total || (summary.errors ?? 0) > 0) {
    gate.reasons.push("Every Arena case must pass with no execution errors");
  }
  if (!champion || !summary) {
    gate.reasons.push("Missing Champion/candidate scorecard");
  } else {
    const qualified = summary.avg_score > champion.avg_score || summary.avg_score >= champion.avg_score - 2 && champion.prompt_chars > 0 && summary.prompt_chars < champion.prompt_chars * 0.7;
    if (!qualified) {
      gate.reasons.push("No qualifying quality/compression improvement");
    }
    if (champion.avg_latency > 0 && summary.avg_latency > champion.avg_latency * 1.35) {
      gate.reasons.push("Latency regression exceeds 35%");
    }
  }
  gate.eligible = gate.reasons.length === 0;
  const failedCases = Boolean(summary && (summary.passed !== summary.total || (summary.errors ?? 0) > 0));
  gate.status = gate.eligible ? "PASS" : contractCheck.status === "FAIL" || failedCases ? "FAIL" : "UNVERIFIED";
  return gate;
}
function gatesMarkdown(gates) {
  const lines = [
    "## Required behavior / promotion gates",
    "",
    "| Candidate | Gate | Eligible | Reason |",
    "| --- | --- | --- | --- |"
  ];
  for (const [cid, gate] of Object.entries(gates)) {
    const reason = (gate.reasons ?? []).join("; ").replace(/\|/g, "\\|").replace(/\n/g, " ");
    lines.push(`| ${cid} | ${gate.status} | ${gate.eligible} | ${reason} |`);
    for (const row of gate.requirements ?? []) {
      const msg = String(row.reason ?? "").replace(/\|/g, "\\|").replace(/\n/g, " ");
      lines.push(`| \u21B3 ${row.id} | ${row.status} | \u2014 | ${msg} |`);
    }
  }
  return lines.join("\n") + "\n";
}
function slugifyReqId(raw, fallback) {
  let slug = raw.toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^[-_]+|[-_]+$/g, "");
  if (!slug || !/^[a-z0-9]/.test(slug)) slug = fallback;
  return slug.slice(0, 48);
}
function draftContract(assetDir, meta, devCases = []) {
  const refs = [];
  const refDir = path4.join(assetDir, "references");
  if (isDir(refDir)) {
    const refRoot = fs4.realpathSync(refDir);
    const walk = (dir) => {
      for (const entry of fs4.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
        const full = path4.join(dir, entry.name);
        if (entry.isDirectory()) {
          walk(full);
        } else if (entry.isFile() && entry.name.endsWith(".md")) {
          const resolved = fs4.realpathSync(full);
          const rel = path4.relative(assetDir, full).split(path4.sep).join("/");
          if (isRelativeTo(resolved, refRoot) && !rel.split("/").includes("evals") && rel.startsWith("references/")) {
            refs.push(rel);
          }
        }
      }
    };
    walk(refDir);
  }
  const requirements = [];
  const seenIds = /* @__PURE__ */ new Set();
  const add = (reqId, must) => {
    const text = String(must).split(/\s+/).join(" ").trim();
    if (!text) return;
    const base = slugifyReqId(reqId, `req-${requirements.length + 1}`);
    let uid = base;
    let idx = 2;
    while (seenIds.has(uid)) {
      uid = `${base.slice(0, 44)}-${idx}`;
      idx++;
    }
    seenIds.add(uid);
    requirements.push({ id: uid, must: text, declaration_patterns: [] });
  };
  const northStar = String(meta.north_star ?? "").trim();
  if (northStar) add("core-north-star", `Preserve core goal: ${northStar}`);
  if (Array.isArray(meta.non_goals)) {
    meta.non_goals.forEach((ng, i) => {
      const ngText = String(ng ?? "").trim();
      if (ngText) add(`non-goal-${i + 1}`, `Respect boundary: ${ngText}`);
    });
  }
  devCases.forEach((c, i) => {
    if (requirements.length >= 8) return;
    const expected = String(c.expected ?? "").trim();
    const caseId = String(c.id ?? `dev-${i + 1}`).trim();
    if (expected) add(`behavior-${caseId}`, expected);
  });
  if (requirements.length === 0) {
    const desc = String(meta.description ?? "").trim() || `Fulfill observable behavior for ${path4.basename(assetDir)}`;
    add("core-behavior", desc);
  }
  return {
    schema_version: 1,
    approved: false,
    approved_by: "",
    references: refs,
    requirements
  };
}
function stageEvidenceFiles(assetDir, candidateId, sources) {
  const assetRoot = fs4.realpathSync(assetDir);
  const evidenceDir = path4.join(assetDir, "evidence", candidateId);
  const staged = {};
  const usedNames = /* @__PURE__ */ new Set();
  for (const src of sources) {
    if (!isFile(src)) throw new ContractError(`Evidence file not found: ${src}`);
    const resolved = fs4.realpathSync(src);
    if (resolved.split(path4.sep).includes("evals") || path4.basename(resolved) === "holdout.yaml") {
      throw new ContractError(`Forbidden evidence path: ${src}`);
    }
    if (isRelativeTo(resolved, assetRoot)) {
      const rel = path4.relative(assetRoot, resolved).split(path4.sep).join("/");
      if (rel.startsWith("evals/")) throw new ContractError(`Forbidden evidence path: ${rel}`);
      staged[rel] = sha256File(resolved);
    } else {
      fs4.mkdirSync(evidenceDir, { recursive: true });
      let name = path4.basename(resolved);
      if (usedNames.has(name)) {
        const parsed = path4.parse(name);
        let idx = 2;
        while (usedNames.has(`${parsed.name}-${idx}${parsed.ext}`)) idx++;
        name = `${parsed.name}-${idx}${parsed.ext}`;
      }
      usedNames.add(name);
      const dst = path4.join(evidenceDir, name);
      fs4.copyFileSync(resolved, dst);
      const rel = path4.relative(assetRoot, fs4.realpathSync(dst)).split(path4.sep).join("/");
      staged[rel] = sha256File(dst);
    }
  }
  return staged;
}
function parseReviewerJson(raw, requirementIds) {
  const text = raw.trim();
  if (text.startsWith("```")) {
    throw new ContractError("Reviewer output must be raw JSON without markdown fences");
  }
  let data;
  try {
    data = JSON.parse(text);
  } catch (err) {
    throw new ContractError(`Invalid reviewer JSON: ${err?.message ?? err}`);
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new ContractError("Reviewer JSON must be an object");
  }
  const reqs = data.requirements ?? data;
  const expectedSet = new Set(requirementIds);
  const actualKeys = reqs && typeof reqs === "object" ? Object.keys(reqs) : [];
  if (!reqs || typeof reqs !== "object" || actualKeys.length !== expectedSet.size || !actualKeys.every((k) => expectedSet.has(k))) {
    throw new ContractError("Reviewer JSON must cover every requirement ID exactly");
  }
  const parsed = {};
  for (const rid of requirementIds) {
    const entry = reqs[rid];
    if (!entry || typeof entry !== "object") {
      throw new ContractError(`Invalid reviewer entry for ${rid}`);
    }
    if (!["PASS", "FAIL", "UNVERIFIED"].includes(entry.status)) {
      throw new ContractError(`Invalid status for ${rid}: ${entry.status}`);
    }
    if (typeof entry.reason !== "string" || !entry.reason.trim()) {
      throw new ContractError(`Empty reason for ${rid}`);
    }
    parsed[rid] = { status: entry.status, reason: entry.reason.trim() };
  }
  return parsed;
}
function buildVerificationRecord(assetDir, candidate, champion, reviewedBy, evidence, requirementResults) {
  if (typeof reviewedBy !== "string" || !reviewedBy.trim()) {
    throw new ContractError("reviewed_by must be non-empty");
  }
  const [contract] = loadContract(assetDir);
  const snap = snapshot(assetDir, candidate, champion);
  const reqMap = {};
  for (const req of contract.requirements) {
    const rid = req.id;
    let status = "UNVERIFIED";
    let reason = "TODO: inspect candidate artifacts and replace with PASS/FAIL + concrete reason";
    if (requirementResults && rid in requirementResults) {
      status = requirementResults[rid].status ?? "UNVERIFIED";
      reason = String(requirementResults[rid].reason ?? "").trim();
    }
    if (!["PASS", "FAIL", "UNVERIFIED"].includes(status) || !reason) {
      throw new ContractError(`Invalid requirement result for ${rid}`);
    }
    reqMap[rid] = { status, reason, evidence: { ...evidence } };
  }
  return {
    schema_version: 1,
    reviewed_by: reviewedBy.trim(),
    snapshot: snap,
    requirements: reqMap
  };
}

// src/adapters/detect.ts
import fs5 from "node:fs";
import os2 from "node:os";
import path5 from "node:path";
var CLI_BINARIES = [
  { binary: "claude", cli: "claude" },
  { binary: "codex", cli: "codex" },
  { binary: "agy", cli: "antigravity" }
];
function isExecutable(p) {
  try {
    const st = fs5.statSync(p);
    if (!st.isFile()) return false;
    if (process.platform === "win32") return true;
    fs5.accessSync(p, fs5.constants.X_OK);
    return true;
  } catch {
    return false;
  }
}
function whichBinary(binary, env = process.env) {
  const pathVar = env.PATH ?? "";
  const sep = process.platform === "win32" ? ";" : ":";
  const exts = process.platform === "win32" ? [".exe", ".cmd", ".bat", ""] : [""];
  for (const dir of pathVar.split(sep)) {
    if (!dir) continue;
    for (const ext of exts) {
      const full = path5.join(dir, binary + ext);
      if (isExecutable(full)) return full;
    }
  }
  return null;
}
function appBundleCandidates(cli) {
  const home = os2.homedir();
  const localBins = [
    path5.join(home, ".local", "bin"),
    path5.join(home, ".npm-global", "bin"),
    path5.join(home, ".volta", "bin"),
    path5.join(home, ".bun", "bin"),
    "/opt/homebrew/bin",
    "/usr/local/bin"
  ];
  const out = [];
  const binName = cli === "antigravity" ? "agy" : cli;
  for (const dir of localBins) {
    out.push({ path: path5.join(dir, binName), source: "local-bin" });
  }
  if (process.platform === "darwin") {
    if (cli === "codex") {
      out.push(
        { path: "/Applications/Codex.app/Contents/Resources/codex", source: "app-bundle" },
        { path: "/Applications/Codex.app/Contents/MacOS/codex", source: "app-bundle" },
        { path: "/Applications/Codex.app/Contents/Resources/bin/codex", source: "app-bundle" },
        { path: path5.join(home, "Applications", "Codex.app", "Contents", "Resources", "codex"), source: "app-bundle" }
      );
    } else if (cli === "antigravity") {
      out.push(
        { path: "/Applications/Antigravity.app/Contents/Resources/app/bin/agy", source: "app-bundle" },
        { path: "/Applications/Antigravity.app/Contents/Resources/bin/agy", source: "app-bundle" },
        { path: "/Applications/Antigravity.app/Contents/MacOS/agy", source: "app-bundle" },
        { path: path5.join(home, ".antigravity", "bin", "agy"), source: "local-bin" }
      );
    } else if (cli === "claude") {
      out.push(
        { path: path5.join(home, ".claude", "local", "claude"), source: "local-bin" },
        { path: "/Applications/Claude.app/Contents/Resources/claude", source: "app-bundle" }
      );
    }
  }
  return out;
}
function detectHostCli(env = process.env) {
  if (env.CLAUDECODE || env.CLAUDE_CODE_ENTRYPOINT || env.CLAUDE_CODE_SESSION_ID) {
    return "claude";
  }
  if (env.CODEX_THREAD_ID || env.CODEX_SESSION_ID || env.CODEX_SANDBOX || env.CODEX_CI || env.CODEX_MANAGED_BY_NPM || env.CODEX_APP) {
    return "codex";
  }
  if (env.ANTIGRAVITY_AGENT || env.ANTIGRAVITY_CONVERSATION_ID || env.ANTIGRAVITY_LS_ADDRESS || env.AGY_REQUIRE_AUTHENTICATED_UI_BOOTSTRAP) {
    return "antigravity";
  }
  return "";
}
function detectHostAgentSession(env = process.env) {
  const cli = detectHostCli(env);
  if (cli) return cli;
  if (env.CURSOR_TRACE_ID || env.CURSOR_AGENT || env.TERM_PROGRAM === "cursor") return "cursor";
  if (env.WINDSURF_SESSION) return "windsurf";
  return "";
}
var cliBinaryCache = /* @__PURE__ */ new Map();
function resolveCliBinary(cli, env = process.env) {
  const useCache = env === process.env;
  const cacheKey = useCache ? `${cli}:${env.PATH ?? ""}` : "";
  if (useCache && cliBinaryCache.has(cacheKey)) {
    return cliBinaryCache.get(cacheKey) ?? null;
  }
  const binName = cli === "antigravity" ? "agy" : cli;
  const fromPath = whichBinary(binName, env);
  if (fromPath) {
    const res = { cli, binaryPath: fromPath, source: "path" };
    if (useCache) cliBinaryCache.set(cacheKey, res);
    return res;
  }
  for (const cand of appBundleCandidates(cli)) {
    if (isExecutable(cand.path)) {
      const res = { cli, binaryPath: cand.path, source: cand.source };
      if (useCache) cliBinaryCache.set(cacheKey, res);
      return res;
    }
  }
  if (useCache) cliBinaryCache.set(cacheKey, null);
  return null;
}
function detectAllInstalledClis(env = process.env) {
  const found = {};
  for (const { cli } of CLI_BINARIES) {
    const det = resolveCliBinary(cli, env);
    if (det) found[cli] = det;
  }
  return found;
}
function detectInstalledCli(env = process.env) {
  for (const { cli } of CLI_BINARIES) {
    if (resolveCliBinary(cli, env)) return cli;
  }
  return "";
}
function detectApiProviders(env = process.env) {
  const providers = [];
  if ((env.OPENROUTER_API_KEY ?? "").trim()) {
    providers.push({
      provider: "openrouter",
      envKey: "OPENROUTER_API_KEY",
      baseUrl: "https://openrouter.ai/api/v1",
      defaultModel: "openai/gpt-4.1-mini"
    });
  }
  if ((env.OPENAI_API_KEY ?? "").trim()) {
    providers.push({
      provider: "openai",
      envKey: "OPENAI_API_KEY",
      baseUrl: (env.OPENAI_BASE_URL ?? "https://api.openai.com/v1").replace(/\/$/, ""),
      defaultModel: "gpt-4.1-mini"
    });
  }
  if ((env.ANTHROPIC_API_KEY ?? "").trim()) {
    providers.push({
      provider: "anthropic",
      envKey: "ANTHROPIC_API_KEY",
      baseUrl: "https://api.anthropic.com/v1",
      defaultModel: "claude-sonnet-4-20250514"
    });
  }
  if ((env.GEMINI_API_KEY ?? "").trim()) {
    providers.push({
      provider: "gemini",
      envKey: "GEMINI_API_KEY",
      baseUrl: "https://generativelanguage.googleapis.com/v1beta",
      defaultModel: "gemini-2.5-flash"
    });
  }
  if ((env.OLLAMA_HOST ?? "").trim()) {
    providers.push({
      provider: "ollama",
      envKey: "OLLAMA_HOST",
      baseUrl: `${env.OLLAMA_HOST.replace(/\/$/, "")}/v1`,
      defaultModel: env.OLLAMA_MODEL ?? "llama3.2"
    });
  }
  return providers;
}
function resolveDefaultCli(cfg = null, explicitCli = "", env = process.env) {
  const explicit = explicitCli.trim().toLowerCase();
  if (VALID_CLIS.includes(explicit)) return explicit;
  const envCli = String(env.SKILL_WALKER_CLI ?? "").trim().toLowerCase();
  if (VALID_CLIS.includes(envCli)) return envCli;
  const configured = String(cfg?.default_cli ?? "").trim().toLowerCase();
  if (VALID_CLIS.includes(configured)) return configured;
  const host = detectHostCli(env);
  if (host) return host;
  const fallback = String(cfg?.fallback_cli ?? "").trim().toLowerCase();
  if (VALID_CLIS.includes(fallback)) return fallback;
  return detectInstalledCli(env) || "claude";
}
function resolveBackend(cfg = null, explicitBackend = "", explicitCli = "", env = process.env) {
  const wanted = (explicitBackend || String(cfg?.default_backend ?? "auto")).trim().toLowerCase();
  const preferredCli = resolveDefaultCli(cfg, explicitCli, env);
  const installed = detectAllInstalledClis(env);
  const hostSession = detectHostAgentSession(env);
  const apis = detectApiProviders(env);
  if (wanted === "cli") {
    const det2 = installed[preferredCli] ?? Object.values(installed)[0];
    if (det2) {
      return {
        mode: "cli",
        cli: det2.cli,
        binaryPath: det2.binaryPath,
        binarySource: det2.source,
        reason: `Explicit CLI adapter (${det2.cli} via ${det2.source})`
      };
    }
    return { mode: "none", reason: `CLI '${preferredCli}' not found in PATH or .app bundles` };
  }
  if (wanted === "host") {
    return {
      mode: "host",
      hostAgent: hostSession || "host-agent",
      reason: `Host-agent delegation mode (${hostSession || "active session"})`
    };
  }
  if (wanted === "api") {
    if (apis.length > 0) {
      return {
        mode: "api",
        apiProvider: apis[0],
        reason: `Direct API adapter (${apis[0].provider})`
      };
    }
    return { mode: "none", reason: "No API key or OLLAMA_HOST found in environment" };
  }
  if (hostSession) {
    return {
      mode: "host",
      hostAgent: hostSession,
      reason: `Active ${hostSession} chat session detected; using host-agent delegation (avoids nested sandbox auth errors)`
    };
  }
  const det = installed[preferredCli] ?? Object.values(installed)[0];
  if (det) {
    return {
      mode: "cli",
      cli: det.cli,
      binaryPath: det.binaryPath,
      binarySource: det.source,
      reason: `Detected ${det.cli} CLI (${det.source})`
    };
  }
  if (apis.length > 0) {
    return {
      mode: "api",
      apiProvider: apis[0],
      reason: `No terminal CLI found; using direct ${apis[0].provider} API`
    };
  }
  return {
    mode: "none",
    reason: "No CLI, host agent session, or API key detected (static diagnosis still works)"
  };
}

// src/adapters/host-adapter.ts
import crypto6 from "node:crypto";
import fs7 from "node:fs";
import path7 from "node:path";

// src/adapters/cli-adapter.ts
import { spawn } from "node:child_process";
import crypto5 from "node:crypto";
import fs6 from "node:fs";
import os3 from "node:os";
import path6 from "node:path";
var BudgetExceededError = class extends Error {
  constructor(message) {
    super(message);
    this.name = "BudgetExceededError";
  }
};
var TOOL_TYPES = /* @__PURE__ */ new Set([
  "command_execution",
  "mcp_tool_call",
  "web_search",
  "file_change",
  "image_generation",
  "custom_tool_call",
  "tool_call"
]);
function estimateUsageFromChars(prompt, output) {
  return {
    input_tokens: Math.max(1, Math.round(prompt.length / 3.5)),
    cached_tokens: 0,
    output_tokens: Math.max(1, Math.round(output.length / 3.5)),
    cost_usd: 0,
    estimated: true,
    model: ""
  };
}
function extractUsageDict(obj, prompt, output) {
  const usageObj = obj.usage ?? obj.tokenUsage ?? obj.token_usage;
  const modelName = String(obj.model ?? obj.model_name ?? "");
  const directCost = toFloat(obj.total_cost_usd ?? obj.cost_usd ?? obj.cost ?? 0);
  if (usageObj && typeof usageObj === "object") {
    const inTok = toInt(usageObj.input_tokens ?? usageObj.prompt_tokens ?? usageObj.inputTokens);
    const cachedTok = toInt(
      usageObj.cached_input_tokens ?? usageObj.cache_read_input_tokens ?? usageObj.cached_tokens ?? usageObj.cachedInputTokens
    );
    const outTok = toInt(usageObj.output_tokens ?? usageObj.completion_tokens ?? usageObj.outputTokens);
    if (inTok > 0 || outTok > 0) {
      return {
        input_tokens: inTok,
        cached_tokens: cachedTok,
        output_tokens: outTok,
        cost_usd: directCost,
        estimated: false,
        model: modelName
      };
    }
  }
  const est = estimateUsageFromChars(prompt, output);
  if (directCost > 0) est.cost_usd = directCost;
  if (modelName) est.model = modelName;
  return est;
}
function extractJsonObject(text) {
  const trimmed = text.trim();
  try {
    const parsed = JSON.parse(trimmed);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return parsed;
  } catch {
  }
  const match = /\{[\s\S]*\}/.exec(trimmed);
  if (match) {
    try {
      const parsed = JSON.parse(match[0]);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return parsed;
    } catch {
      return null;
    }
  }
  return null;
}
function symlinkIfExists(src, dst) {
  if (fs6.existsSync(src) && !fs6.existsSync(dst) && !isSymlink(dst)) {
    fs6.mkdirSync(path6.dirname(dst), { recursive: true });
    try {
      fs6.symlinkSync(src, dst);
    } catch {
    }
  }
}
function buildIsolatedEnv(realHome, tmpHome) {
  fs6.mkdirSync(path6.join(tmpHome, ".agents", "skills"), { recursive: true });
  fs6.mkdirSync(path6.join(tmpHome, ".claude", "skills"), { recursive: true });
  fs6.mkdirSync(path6.join(tmpHome, ".codex"), { recursive: true });
  fs6.mkdirSync(path6.join(tmpHome, ".gemini"), { recursive: true });
  for (const fname of ["auth.json", "credentials.json"]) {
    symlinkIfExists(path6.join(realHome, ".codex", fname), path6.join(tmpHome, ".codex", fname));
  }
  for (const fname of ["oauth_creds.json", "google_accounts.json"]) {
    symlinkIfExists(path6.join(realHome, ".gemini", fname), path6.join(tmpHome, ".gemini", fname));
  }
  for (const fname of [".credentials.json", "credentials.json"]) {
    symlinkIfExists(path6.join(realHome, ".claude", fname), path6.join(tmpHome, ".claude", fname));
  }
  return {
    ...process.env,
    HOME: tmpHome,
    CODEX_HOME: path6.join(tmpHome, ".codex")
  };
}
function runBounded(cmd, opts = {}) {
  return new Promise((resolve, reject) => {
    const [bin, ...args] = cmd;
    const child = spawn(bin, args, {
      cwd: opts.cwd,
      env: opts.env ?? process.env,
      detached: process.platform !== "win32",
      stdio: ["pipe", "pipe", "pipe"]
    });
    const stdoutChunks = [];
    const stderrChunks = [];
    let totalBytes = 0;
    let pending = "";
    const tools = /* @__PURE__ */ new Set();
    let turns = 0;
    const totals = { input_tokens: 0, output_tokens: 0 };
    let settled = false;
    const killGroup = () => {
      try {
        if (child.pid) {
          if (process.platform !== "win32") {
            process.kill(-child.pid, "SIGKILL");
          } else {
            child.kill("SIGKILL");
          }
        }
      } catch {
      }
    };
    const fail = (err) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      killGroup();
      reject(err);
    };
    const timeoutMs = (opts.timeoutSec ?? 120) * 1e3;
    const timer = setTimeout(() => {
      fail(new Error(`Command timed out after ${opts.timeoutSec ?? 120}s`));
    }, timeoutMs);
    child.on("error", (err) => fail(err));
    if (child.stdin) {
      if (opts.input !== void 0) {
        child.stdin.write(opts.input, "utf-8");
      }
      child.stdin.end();
    }
    child.stdout?.on("data", (chunk) => {
      stdoutChunks.push(chunk);
      totalBytes += chunk.length;
      if (totalBytes > 8e6) {
        fail(new BudgetExceededError("CLI transcript exceeds 8 MB"));
        return;
      }
      if (!opts.budget) return;
      pending += chunk.toString("utf-8");
      let nl = pending.indexOf("\n");
      while (nl !== -1) {
        const line = pending.slice(0, nl).trim();
        pending = pending.slice(nl + 1);
        nl = pending.indexOf("\n");
        if (!line.startsWith("{")) continue;
        let event;
        try {
          event = JSON.parse(line);
        } catch {
          continue;
        }
        if (!event || typeof event !== "object") continue;
        if (event.type === "assistant" && event.message && Array.isArray(event.message.content)) {
          for (const item of event.message.content) {
            if (item && (item.type === "tool_use" || item.type === "server_tool_use") && typeof item.id === "string") {
              tools.add(item.id);
              if (tools.size > opts.budget.max_tool_calls) {
                fail(new BudgetExceededError("Tool-call budget exceeded"));
                return;
              }
            }
          }
        }
        if (event.item && TOOL_TYPES.has(event.item.type) && (event.type === "item.started" || event.type === "item.completed")) {
          tools.add(String(event.item.id ?? tools.size));
          if (tools.size > opts.budget.max_tool_calls) {
            fail(new BudgetExceededError("Tool-call budget exceeded"));
            return;
          }
        }
        if (event.type === "turn.completed" || event.type === "result") {
          turns++;
          if (turns > opts.budget.max_model_calls) {
            fail(new BudgetExceededError("CLI-turn budget exceeded"));
            return;
          }
          if (event.usage && typeof event.usage === "object") {
            for (const field of ["input_tokens", "output_tokens"]) {
              const v = event.usage[field];
              if (typeof v === "number" && Number.isInteger(v)) {
                totals[field] += v;
                const cap = field === "input_tokens" ? opts.budget.max_input_tokens : opts.budget.max_output_tokens;
                if (totals[field] > cap) {
                  fail(new BudgetExceededError(`${field} budget exceeded`));
                  return;
                }
              }
            }
          }
        }
      }
    });
    child.stderr?.on("data", (chunk) => {
      stderrChunks.push(chunk);
      totalBytes += chunk.length;
      if (totalBytes > 8e6) {
        fail(new BudgetExceededError("CLI transcript exceeds 8 MB"));
      }
    });
    child.on("close", (code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve({
        status: code ?? 1,
        stdout: Buffer.concat(stdoutChunks).toString("utf-8"),
        stderr: Buffer.concat(stderrChunks).toString("utf-8")
      });
    });
  });
}
function collectArtifacts(tmpCwd, workspaceFiles, artifactDir) {
  const artifacts = {};
  if (!artifactDir) return artifacts;
  const resolvedRoot = fs6.realpathSync(tmpCwd);
  let totalSize = 0;
  const walk = (dir) => {
    for (const entry of fs6.readdirSync(dir, { withFileTypes: true })) {
      const full = path6.join(dir, entry.name);
      if (isSymlink(full)) continue;
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile()) {
        const resolved = fs6.realpathSync(full);
        if (!isRelativeTo(resolved, resolvedRoot)) continue;
        const name = path6.relative(resolvedRoot, resolved).split(path6.sep).join("/");
        if (workspaceFiles && name in workspaceFiles) continue;
        const size = fs6.statSync(resolved).size;
        if (size > 1e7) throw new Error("Artifact exceeds 10 MB");
        if (Object.keys(artifacts).length >= 128) throw new Error("More than 128 artifacts");
        totalSize += size;
        if (totalSize > 2e7) throw new Error("Artifacts exceed 20 MB");
        const content = fs6.readFileSync(resolved);
        const dst = path6.join(artifactDir, name);
        fs6.mkdirSync(path6.dirname(dst), { recursive: true });
        fs6.writeFileSync(dst, content);
        artifacts[name] = {
          path: dst,
          sha256: crypto5.createHash("sha256").update(content).digest("hex"),
          size: content.length
        };
      }
    }
  };
  walk(tmpCwd);
  return artifacts;
}
async function runCliPrompt(cliName, opts) {
  const effort = (opts.effort ?? "").trim().toLowerCase();
  if (effort && !VALID_EFFORTS.includes(effort)) {
    throw new Error(`Unsupported reasoning effort: ${effort}`);
  }
  const allowTools = opts.allowTools ?? true;
  const effectivePrompt = allowTools ? opts.prompt : `Do NOT call any tools, shell commands, or file operations. Answer directly using only the prompt.

${opts.prompt}`;
  const detected = resolveCliBinary(cliName);
  const binPath = detected ? detected.binaryPath : cliName === "antigravity" ? "agy" : cliName;
  const tmpCwd = fs6.mkdtempSync(path6.join(os3.tmpdir(), "sw-cwd-"));
  const tmpHome = fs6.mkdtempSync(path6.join(os3.tmpdir(), "sw-home-"));
  const start = performance.now();
  try {
    const runCwd = opts.isolated ? tmpCwd : void 0;
    const runEnv = opts.isolated && cliName !== "antigravity" ? buildIsolatedEnv(os3.homedir(), tmpHome) : void 0;
    if (opts.workspaceFiles) {
      const resolvedCwd = fs6.realpathSync(tmpCwd);
      for (const [name, content] of Object.entries(opts.workspaceFiles)) {
        const target = path6.resolve(resolvedCwd, name);
        if (!isRelativeTo(target, resolvedCwd)) {
          throw new Error("Workspace path escapes temporary directory");
        }
        fs6.mkdirSync(path6.dirname(target), { recursive: true });
        fs6.writeFileSync(target, content);
      }
    }
    const finish = (text, usage) => {
      const elapsedSec = (performance.now() - start) / 1e3;
      usage.artifacts = collectArtifacts(tmpCwd, opts.workspaceFiles, opts.artifactDir);
      return { text, elapsedSec, usage };
    };
    if (cliName === "claude") {
      const cmd = [binPath, "-p", "--output-format", "stream-json", "--verbose"];
      if (opts.isolated) {
        cmd.push("--safe-mode", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence");
        if (!allowTools) cmd.push("--tools", "", "--permission-mode", "dontAsk");
        else if (!opts.evaluation) cmd.push("--tools", "Read,Glob,Grep", "--permission-mode", "dontAsk");
      }
      if (opts.model) cmd.push("--model", opts.model);
      if (effort) cmd.push("--effort", effort);
      const proc = await runBounded(cmd, {
        input: effectivePrompt,
        cwd: runCwd,
        env: runEnv,
        timeoutSec: opts.timeoutSec ?? 120,
        budget: opts.budget
      });
      if (proc.status !== 0) {
        throw new Error(`claude failed (exit ${proc.status}): ${(proc.stderr || proc.stdout).trim()}`);
      }
      const rawOut = proc.stdout.trim();
      const streamed = decodeStream(rawOut);
      const parsed = streamed ? streamed[0] : extractJsonObject(rawOut);
      if (parsed) {
        if (parsed.is_error === true) throw new Error("CLI returned an error result");
        const text = String(parsed.result ?? parsed.text ?? rawOut).trim();
        const usage = extractUsageDict(parsed, opts.prompt, text);
        if (streamed) Object.assign(usage, streamed[1]);
        return finish(text, usage);
      }
      return finish(rawOut, estimateUsageFromChars(opts.prompt, rawOut));
    }
    if (cliName === "codex") {
      const outPath = path6.join(tmpHome, "codex-out.txt");
      const cmd = [
        binPath,
        "exec",
        "--skip-git-repo-check",
        "--ephemeral",
        "--sandbox",
        opts.evaluation && allowTools ? "workspace-write" : "read-only",
        "--json"
      ];
      if (opts.model) cmd.push("-m", opts.model);
      if (effort) cmd.push("-c", `model_reasoning_effort=${effort}`);
      if (opts.isolated) cmd.push("--ignore-user-config", "--ignore-rules", "--no-subagents");
      cmd.push("-o", outPath, "-");
      const proc = await runBounded(cmd, {
        input: effectivePrompt,
        cwd: runCwd,
        env: runEnv,
        timeoutSec: opts.timeoutSec ?? 120,
        budget: opts.budget
      });
      if (proc.status !== 0) {
        throw new Error(`codex failed (exit ${proc.status}): ${(proc.stderr || proc.stdout).trim()}`);
      }
      if (isFile(outPath) && fs6.statSync(outPath).size > (opts.budget?.max_output_bytes ?? 8e6)) {
        throw new BudgetExceededError("Final output exceeds byte budget");
      }
      const text = isFile(outPath) ? fs6.readFileSync(outPath, "utf-8").trim() : proc.stdout.trim();
      let usage = estimateUsageFromChars(opts.prompt, text);
      let detectedModel = opts.model ?? "";
      const toolIds = /* @__PURE__ */ new Set();
      let completedTurns = 0;
      const totals = { input_tokens: 0, cached_tokens: 0, output_tokens: 0 };
      for (const line of proc.stdout.split(/\r?\n/)) {
        const t = line.trim();
        if (!t.startsWith("{")) continue;
        let ev;
        try {
          ev = JSON.parse(t);
        } catch {
          continue;
        }
        if (!ev || typeof ev !== "object") continue;
        if (!detectedModel && typeof ev.model === "string") detectedModel = ev.model;
        if (ev.type === "item.completed" && ev.item && TOOL_TYPES.has(ev.item.type)) {
          toolIds.add(String(ev.item.id ?? toolIds.size));
        }
        if (ev.type === "turn.completed") completedTurns++;
        if (ev.usage && typeof ev.usage === "object") {
          const inTok = toInt(ev.usage.input_tokens);
          const cachedTok = toInt(ev.usage.cached_input_tokens);
          const outTok = toInt(ev.usage.output_tokens);
          if (inTok > 0 || outTok > 0) {
            totals.input_tokens += inTok;
            totals.cached_tokens += cachedTok;
            totals.output_tokens += outTok;
            usage = {
              ...totals,
              cost_usd: 0,
              estimated: false,
              model: detectedModel
            };
          }
        }
      }
      if (completedTurns > 0) {
        usage.tool_calls = toolIds.size;
        usage.model_calls = completedTurns;
      }
      if (detectedModel && !usage.model) usage.model = detectedModel;
      return finish(text, usage);
    }
    if (cliName === "antigravity") {
      const cmd = [binPath, "--disable-slash-commands", "--output-format", "stream-json"];
      if (opts.model) cmd.push("--model", opts.model);
      if (effort) cmd.push("--effort", effort);
      if (opts.isolated) {
        cmd.push("--no-server", "--sandbox", "--settings", "{}");
        if (!opts.evaluation || !allowTools) cmd.push("--mode", "plan");
      }
      cmd.push(`-p=${effectivePrompt}`);
      const proc = await runBounded(cmd, {
        cwd: runCwd,
        env: runEnv,
        timeoutSec: opts.timeoutSec ?? 120,
        budget: opts.budget
      });
      if (proc.status !== 0) {
        throw new Error(`antigravity (agy) failed (exit ${proc.status}): ${(proc.stderr || proc.stdout).trim()}`);
      }
      const rawOut = proc.stdout.trim();
      const streamed = decodeStream(rawOut);
      const parsed = streamed ? streamed[0] : extractJsonObject(rawOut);
      if (parsed) {
        if (parsed.is_error === true) throw new Error("CLI returned an error result");
        const text = String(parsed.result ?? parsed.response ?? parsed.text ?? parsed.output ?? parsed.content ?? rawOut).trim();
        const usage = extractUsageDict(parsed, opts.prompt, text);
        if (streamed) Object.assign(usage, streamed[1]);
        return finish(text, usage);
      }
      return finish(rawOut, estimateUsageFromChars(opts.prompt, rawOut));
    }
    throw new Error(`Unsupported CLI backend: ${cliName}`);
  } finally {
    fs6.rmSync(tmpCwd, { recursive: true, force: true });
    fs6.rmSync(tmpHome, { recursive: true, force: true });
  }
}

// src/adapters/host-adapter.ts
function createHostJob(params) {
  const kind = params.kind ?? "arena";
  const jobId = `${params.asset || kind}-${Date.now()}-${crypto6.randomBytes(3).toString("hex")}`;
  const manifest = {
    schema_version: 1,
    kind,
    job_id: jobId,
    asset: params.asset,
    split: params.split,
    host_agent: params.hostAgent,
    created_at: (/* @__PURE__ */ new Date()).toISOString(),
    status: "pending",
    items: params.items.map((item) => ({
      ...item,
      status: "pending"
    }))
  };
  const jobPath = path7.join(paths.jobsDir, `${jobId}.json`);
  writeJsonAtomically(jobPath, manifest);
  return manifest;
}
function loadHostJob(jobId) {
  const jobPath = path7.join(paths.jobsDir, `${jobId}.json`);
  if (!isFile(jobPath)) return null;
  const data = loadJsonState(jobPath);
  if (!data || data.schema_version !== 1 || !Array.isArray(data.items)) return null;
  return { kind: "arena", ...data };
}
function applySubmission(job, entry) {
  const item = job.items.find((i) => i.item_id === entry.item_id);
  if (!item) throw new Error(`Item '${entry.item_id}' not found in job '${job.job_id}'`);
  if (entry.error) {
    item.status = "error";
    item.error = entry.error;
    return;
  }
  const output = String(entry.output ?? "");
  item.status = "completed";
  item.output = output;
  item.elapsed_sec = entry.elapsed_sec ?? 1;
  if (typeof entry.score === "number" && Number.isFinite(entry.score)) {
    item.score = Math.max(0, Math.min(100, entry.score));
  }
  if (typeof entry.pass === "boolean") {
    item.pass = entry.pass;
  } else if (typeof item.score === "number") {
    item.pass = item.score >= 70;
  }
  if (entry.reason) {
    item.reason = entry.reason;
  }
  item.usage = typeof entry.input_tokens === "number" && typeof entry.output_tokens === "number" ? {
    input_tokens: entry.input_tokens,
    cached_tokens: 0,
    output_tokens: entry.output_tokens,
    cost_usd: 0,
    estimated: false,
    model: job.host_agent,
    tool_calls: 0,
    model_calls: 1
  } : estimateUsageFromChars(item.prompt, output);
}
function submitHostJobItem(jobId, itemId, output, options = {}) {
  const job = loadHostJob(jobId);
  if (!job) throw new Error(`Host job not found: ${jobId}`);
  applySubmission(job, {
    item_id: itemId,
    output,
    elapsed_sec: options.elapsedSec,
    input_tokens: options.inputTokens,
    output_tokens: options.outputTokens,
    score: options.score,
    pass: options.pass,
    reason: options.reason,
    error: options.error
  });
  if (job.items.every((i) => i.status !== "pending")) {
    job.status = "completed";
  }
  const jobPath = path7.join(paths.jobsDir, `${jobId}.json`);
  writeJsonAtomically(jobPath, job);
  return job;
}
function submitHostJobBatch(jobId, entries) {
  const job = loadHostJob(jobId);
  if (!job) throw new Error(`Host job not found: ${jobId}`);
  for (const entry of entries) {
    applySubmission(job, entry);
  }
  if (job.items.every((i) => i.status !== "pending")) {
    job.status = "completed";
  }
  const jobPath = path7.join(paths.jobsDir, `${jobId}.json`);
  writeJsonAtomically(jobPath, job);
  return job;
}
function listHostJobs() {
  if (!fs7.existsSync(paths.jobsDir)) return [];
  const out = [];
  for (const name of fs7.readdirSync(paths.jobsDir).sort()) {
    if (!name.endsWith(".json")) continue;
    const job = loadHostJob(name.slice(0, -5));
    if (job) out.push(job);
  }
  return out;
}

// src/adapters/api-adapter.ts
async function runApiPrompt(provider, opts, env = process.env) {
  const model = (opts.model || provider.defaultModel).trim();
  const apiKey = (env[provider.envKey] ?? "").trim();
  const timeoutMs = (opts.timeoutSec ?? 120) * 1e3;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const start = performance.now();
  try {
    if (provider.provider === "anthropic") {
      const res2 = await fetch(`${provider.baseUrl}/messages`, {
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-api-key": apiKey,
          "anthropic-version": "2023-06-01"
        },
        body: JSON.stringify({
          model,
          max_tokens: opts.budget?.max_output_tokens ?? 4096,
          messages: [{ role: "user", content: opts.prompt }]
        }),
        signal: controller.signal
      });
      if (!res2.ok) throw new Error(`Anthropic API failed (${res2.status}): ${await res2.text()}`);
      const data2 = await res2.json();
      const text2 = Array.isArray(data2.content) ? data2.content.map((c) => String(c.text ?? "")).join("").trim() : "";
      const elapsedSec2 = (performance.now() - start) / 1e3;
      const usage2 = data2.usage ? {
        input_tokens: Number(data2.usage.input_tokens ?? 0),
        cached_tokens: Number(data2.usage.cache_read_input_tokens ?? 0),
        output_tokens: Number(data2.usage.output_tokens ?? 0),
        cost_usd: 0,
        estimated: false,
        model: String(data2.model ?? model),
        tool_calls: 0,
        model_calls: 1,
        artifacts: {}
      } : { ...estimateUsageFromChars(opts.prompt, text2), artifacts: {} };
      return { text: text2, elapsedSec: elapsedSec2, usage: usage2 };
    }
    if (provider.provider === "gemini") {
      const url = `${provider.baseUrl}/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(apiKey)}`;
      const res2 = await fetch(url, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          contents: [{ role: "user", parts: [{ text: opts.prompt }] }]
        }),
        signal: controller.signal
      });
      if (!res2.ok) throw new Error(`Gemini API failed (${res2.status}): ${await res2.text()}`);
      const data2 = await res2.json();
      const parts = data2.candidates?.[0]?.content?.parts ?? [];
      const text2 = parts.map((p) => String(p.text ?? "")).join("").trim();
      const elapsedSec2 = (performance.now() - start) / 1e3;
      const meta = data2.usageMetadata;
      const usage2 = meta ? {
        input_tokens: Number(meta.promptTokenCount ?? 0),
        cached_tokens: Number(meta.cachedContentTokenCount ?? 0),
        output_tokens: Number(meta.candidatesTokenCount ?? 0),
        cost_usd: 0,
        estimated: false,
        model,
        tool_calls: 0,
        model_calls: 1,
        artifacts: {}
      } : { ...estimateUsageFromChars(opts.prompt, text2), artifacts: {} };
      return { text: text2, elapsedSec: elapsedSec2, usage: usage2 };
    }
    const headers = { "content-type": "application/json" };
    if (apiKey && provider.provider !== "ollama") {
      headers.authorization = `Bearer ${apiKey}`;
    }
    const res = await fetch(`${provider.baseUrl}/chat/completions`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        model,
        messages: [{ role: "user", content: opts.prompt }]
      }),
      signal: controller.signal
    });
    if (!res.ok) throw new Error(`${provider.provider} API failed (${res.status}): ${await res.text()}`);
    const data = await res.json();
    const text = String(data.choices?.[0]?.message?.content ?? "").trim();
    const elapsedSec = (performance.now() - start) / 1e3;
    const u = data.usage;
    const usage = u ? {
      input_tokens: Number(u.prompt_tokens ?? 0),
      cached_tokens: Number(u.prompt_tokens_details?.cached_tokens ?? 0),
      output_tokens: Number(u.completion_tokens ?? 0),
      cost_usd: 0,
      estimated: false,
      model: String(data.model ?? model),
      tool_calls: 0,
      model_calls: 1,
      artifacts: {}
    } : { ...estimateUsageFromChars(opts.prompt, text), artifacts: {} };
    return { text, elapsedSec, usage };
  } finally {
    clearTimeout(timer);
  }
}

// src/adapters/runner.ts
var HostDelegationRequiredError = class extends Error {
  hostAgent;
  constructor(hostAgent) {
    super(
      `No terminal CLI found; active host session '${hostAgent}' detected. Use host-delegation job workflow (walker job list / submit / finalize).`
    );
    this.name = "HostDelegationRequiredError";
    this.hostAgent = hostAgent;
  }
};
async function runModelPrompt(cfg, opts) {
  const resolved = opts.resolved ?? resolveBackend(cfg, opts.backend ?? "", opts.cli ?? "");
  if (resolved.mode === "cli" && resolved.cli) {
    const result = await runCliPrompt(resolved.cli, opts);
    return { result, resolved };
  }
  if (resolved.mode === "api" && resolved.apiProvider) {
    const result = await runApiPrompt(resolved.apiProvider, opts);
    return { result, resolved };
  }
  if (resolved.mode === "host") {
    throw new HostDelegationRequiredError(resolved.hostAgent ?? "host-agent");
  }
  throw new Error(resolved.reason);
}

// src/diagnosis/sleep-model.ts
function bareVerdict(championScore, bareScore) {
  if (typeof championScore !== "number" || typeof bareScore !== "number") {
    return { badge: "\uC544\uC9C1 \uBE44\uAD50 \uC804", delta: null, state: "untested" };
  }
  const delta = Math.round((championScore - bareScore) * 10) / 10;
  if (delta >= 5) {
    return { badge: `\uD6A8\uACFC \uC788\uC74C (\uC2A4\uD0AC \uC5C6\uC74C \uB300\uBE44 +${delta.toFixed(1)}\uC810)`, delta, state: "awake" };
  }
  if (delta <= -5) {
    return { badge: `\uC624\uD788\uB824 \uBC29\uD574 (\uC2A4\uD0AC \uC5C6\uC74C \uB300\uBE44 ${delta.toFixed(1)}\uC810 \u2014 \uC0AD\uC81C \uCD94\uCC9C)`, delta, state: "drag" };
  }
  const sign = delta >= 0 ? "+" : "";
  return { badge: `\uD6A8\uACFC \uBE44\uC2B7 (\uC2A4\uD0AC \uC5C6\uC74C\uACFC ${sign}${delta.toFixed(1)}\uC810 \u2014 \uC9C0\uC6CC\uB3C4 \uB428)`, delta, state: "asleep" };
}
function classifyPortfolioSleep(portfolio, bareDeltas = {}) {
  const skills = (portfolio.skills ?? []).filter(
    (s) => s.status === "registered" || s.status === "unregistered"
  );
  const bloatedSet = /* @__PURE__ */ new Map();
  for (const b of portfolio.bloated ?? []) {
    bloatedSet.set(b.name, b.reasons ?? []);
  }
  const frictionMap = /* @__PURE__ */ new Map();
  for (const c of portfolio.collisions ?? []) {
    if (c.severity === "high" || c.both_lack_boundary) {
      frictionMap.set(c.skill_a, [...frictionMap.get(c.skill_a) ?? [], `${c.skill_b}\uC640 \uC5ED\uD560\uC774 \uACB9\uCE68`]);
      frictionMap.set(c.skill_b, [...frictionMap.get(c.skill_b) ?? [], `${c.skill_a}\uC640 \uC5ED\uD560\uC774 \uACB9\uCE68`]);
    }
  }
  for (const d of portfolio.duplicate_copies ?? []) {
    const msg = d.content_differs ? "\uB2E4\uB978 \uD3F4\uB354\uC5D0 \uB0B4\uC6A9\uC774 \uB2E4\uB978 \uBCF5\uC0AC\uBCF8\uC774 \uC788\uC74C" : "\uC5EC\uB7EC \uD3F4\uB354\uC5D0 \uB611\uAC19\uC740 \uD30C\uC77C\uC774 \uC911\uBCF5\uB428";
    frictionMap.set(d.name, [...frictionMap.get(d.name) ?? [], msg]);
  }
  const unusedSet = new Set(portfolio.usage?.unused_skills ?? []);
  const items = [];
  const counts = { awake: 0, heavy: 0, asleep: 0, friction: 0 };
  for (const s of skills) {
    const name = String(s.name);
    const delta = name in bareDeltas ? bareDeltas[name] : null;
    const fric = frictionMap.get(name) ?? [];
    const bloat = bloatedSet.get(name) ?? [];
    const isUnused = unusedSet.has(name);
    let state = "awake";
    const reasons = [];
    let action = "\uADF8\uB300\uB85C \uC4F0\uAE30";
    if (delta !== null && delta <= 2) {
      state = "asleep";
      reasons.push(
        delta < -2 ? `\uC2A4\uD0AC \uC5C6\uC74C\uBCF4\uB2E4 \uC624\uD788\uB824 \uBABB\uD568 (${delta.toFixed(1)}\uC810)` : `\uC2A4\uD0AC \uC5C6\uC74C\uACFC \uCC28\uC774 \uC5C6\uC74C (${delta >= 0 ? "+" : ""}${delta.toFixed(1)}\uC810)`
      );
      if (isUnused) reasons.push(`\uCD5C\uADFC ${portfolio.usage?.days ?? 30}\uC77C\uAC04 \uC548 \uC500`);
      action = "\uC0AD\uC81C \uCD94\uCC9C";
    } else if (fric.length > 0) {
      state = "friction";
      reasons.push(...fric.slice(0, 2));
      action = "\uC911\uBCF5 \uC815\uB9AC \xB7 \uC5ED\uD560 \uB098\uB204\uAE30";
    } else if (isUnused) {
      state = "asleep";
      reasons.push(`\uCD5C\uADFC ${portfolio.usage?.days ?? 30}\uC77C\uAC04 \uD55C \uBC88\uB3C4 \uC548 \uC500`);
      if (bloat.length > 0) reasons.push("\uB0B4\uC6A9\uB3C4 \uAE40");
      action = "\uC548 \uC4F0\uBA74 \uC0AD\uC81C \uAC80\uD1A0";
    } else if (bloat.length > 0) {
      state = "heavy";
      reasons.push("\uC124\uBA85\uC774 \uB108\uBB34 \uAE38\uC5B4 AI\uAC00 \uB290\uB824\uC9C8 \uC218 \uC788\uC74C");
      action = "\uD575\uC2EC\uB9CC \uB0A8\uAE30\uACE0 \uC9E7\uAC8C \uC904\uC774\uAE30";
    } else {
      state = "awake";
      if (delta !== null && delta > 2) reasons.push(`\uC2A4\uD0AC \uC5C6\uC74C \uB300\uBE44 +${delta.toFixed(1)}\uC810 \uB354 \uC798\uD568`);
      else reasons.push("\uC798 \uC4F0\uC774\uACE0 \uC788\uACE0 \uBB38\uC81C\uC5C6\uC74C");
    }
    counts[state]++;
    items.push({
      name,
      state,
      reasons,
      action,
      desc_tokens: Number(s.desc_tokens ?? 0),
      body_tokens: Number(s.body_tokens ?? 0),
      bare_delta: delta
    });
  }
  const total = skills.length;
  const awakePct = total > 0 ? Math.round(counts.awake / total * 100) : 100;
  const nonAwake = total - counts.awake;
  const asleepOrHeavyPct = total > 0 ? Math.round(nonAwake / total * 100) : 0;
  const totalDesc = Number(portfolio.summary?.total_desc_tokens ?? 0);
  const reclaimableDesc = items.filter((i) => i.state === "asleep" || i.state === "friction").reduce((acc, i) => acc + i.desc_tokens, 0);
  const reclaimablePct = totalDesc > 0 ? Math.round(reclaimableDesc / totalDesc * 100) : 0;
  const headline = total === 0 ? "\uC124\uCE58\uB41C \uC2A4\uD0AC\uC774 \uC544\uC9C1 \uC5C6\uC2B5\uB2C8\uB2E4." : nonAwake === 0 ? `\uC2A4\uD0AC ${total}\uAC1C\uAC00 \uBAA8\uB450 \uAE54\uB054\uD558\uAC8C \uC798 \uC4F0\uC774\uACE0 \uC788\uC5B4\uC694.` : `\uC2A4\uD0AC ${total}\uAC1C \uC911 ${nonAwake}\uAC1C\uB294 \uC548 \uC4F0\uAC70\uB098 \uB108\uBB34 \uAE38\uC5B4\uC11C \uC815\uB9AC\uAC00 \uD544\uC694\uD574\uC694.`;
  const priorityRank = { asleep: 0, friction: 1, heavy: 2, awake: 3 };
  const priorities = items.filter((i) => i.state !== "awake").sort(
    (a, b) => priorityRank[a.state] - priorityRank[b.state] || b.body_tokens - a.body_tokens || a.name.localeCompare(b.name)
  );
  return {
    total,
    counts,
    awake_pct: awakePct,
    asleep_or_heavy_pct: asleepOrHeavyPct,
    reclaimable_desc_tokens: reclaimableDesc,
    reclaimable_pct: reclaimablePct,
    headline,
    priorities,
    items
  };
}

// src/pipelines/arena.ts
var DEFAULT_JOBS = 8;
function candidateEntries(assetDir) {
  const dir = path8.join(assetDir, "candidates");
  const out = {};
  if (!isDir(dir)) return out;
  for (const entry of fs8.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    if (entry.isFile() && entry.name.startsWith("challenger_") && entry.name.endsWith(".md")) {
      out[entry.name.slice(0, -3)] = path8.join(dir, entry.name);
    } else if (entry.isDirectory() && entry.name.startsWith("challenger_")) {
      const skillMd = path8.join(dir, entry.name, "SKILL.md");
      if (isFile(skillMd)) out[entry.name] = skillMd;
    }
  }
  return out;
}
function promotionInputs(assetDir, suitePath) {
  const cfg = parseYamlMapping(paths.configPath);
  const settings = {};
  for (const [k, v] of Object.entries(cfg)) {
    if (k === "judge" || k === "budget" || k.startsWith("judge_") || k.startsWith("default_")) {
      if (k !== "default_jobs") settings[k] = v;
    }
  }
  const sortedKeys = Object.keys(settings).sort();
  const normalized = {};
  for (const k of sortedKeys) normalized[k] = settings[k];
  return {
    suite: fileSha256(suitePath),
    meta: fileSha256(path8.join(assetDir, "meta.yaml")),
    settings: crypto7.createHash("sha256").update(JSON.stringify(normalized)).digest("hex"),
    pricing: fileSha256(paths.pricingPath)
  };
}
function buildGenerationPrompt(candId, candText, caseInput) {
  if (candId === "bare") {
    return `Solve the following task directly and accurately without any external skill instructions.

## Task
${caseInput}
`;
  }
  return `Follow the provided skill instructions carefully to solve the task below.

## Skill Instructions
${candText}

## Task
${caseInput}
`;
}
function parseJudgeResponse(raw) {
  let text = raw.trim();
  if (text.startsWith("```")) {
    text = text.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
  }
  const match = /\{[\s\S]*\}/.exec(text);
  if (match) {
    try {
      const obj = JSON.parse(match[0]);
      const score = Math.max(0, Math.min(100, toFloat(obj.score ?? 0)));
      const pass = typeof obj.pass === "boolean" ? obj.pass : score >= 70;
      const reason = String(obj.reason ?? "").trim() || "Evaluated by judge";
      return { score, pass, reason };
    } catch {
    }
  }
  return { score: 0, pass: false, reason: `Judge parse error: ${text.slice(0, 120)}` };
}
function parseBatchJudgeResponse(raw, expectedCandidates) {
  let text = raw.trim();
  if (text.startsWith("```")) {
    text = text.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
  }
  const match = /\{[\s\S]*\}/.exec(text);
  if (!match) return {};
  try {
    const obj = JSON.parse(match[0]);
    const container = obj.results && typeof obj.results === "object" && !Array.isArray(obj.results) ? obj.results : obj;
    const out = {};
    for (const cid of expectedCandidates) {
      const entry = container[cid];
      if (!entry || typeof entry !== "object") continue;
      const score = Math.max(0, Math.min(100, toFloat(entry.score ?? 0)));
      const pass = typeof entry.pass === "boolean" ? entry.pass : score >= 70;
      const reason = String(entry.reason ?? "").trim() || "Evaluated by batch judge";
      out[cid] = { score, pass, reason };
    }
    return out;
  } catch {
    return {};
  }
}
async function runPool(items, concurrency, fn) {
  const results = new Array(items.length);
  let nextIdx = 0;
  const workers = Array.from({ length: Math.max(1, Math.min(concurrency, items.length)) }, async () => {
    while (nextIdx < items.length) {
      const i = nextIdx++;
      results[i] = await fn(items[i]);
    }
  });
  await Promise.all(workers);
  return results;
}
function summarizeArenaResults(details, candidateMeta) {
  const byCand = /* @__PURE__ */ new Map();
  for (const row of details) {
    const cid = String(row.candidate ?? "");
    const list = byCand.get(cid) ?? [];
    list.push(row);
    byCand.set(cid, list);
  }
  const summaries = [];
  for (const [cid, rows] of byCand.entries()) {
    const total = rows.length;
    const passed = rows.filter((r) => r.pass === true && !r.error).length;
    const errors = rows.filter((r) => Boolean(r.error)).length;
    const avgScore = total > 0 ? rows.reduce((a, r) => a + toFloat(r.score), 0) / total : 0;
    const avgLatency = total > 0 ? rows.reduce((a, r) => a + toFloat(r.latency_sec), 0) / total : 0;
    const totalIn = rows.reduce((a, r) => a + toInt(r.usage?.input_tokens), 0);
    const totalOut = rows.reduce((a, r) => a + toInt(r.usage?.output_tokens), 0);
    const totalCost = rows.reduce((a, r) => a + toFloat(r.cost_usd), 0);
    const budgetVerified = rows.length > 0 && rows.every((r) => r.budget_check?.verified === true);
    summaries.push({
      id: cid,
      total,
      passed,
      errors,
      avg_score: Math.round(avgScore * 10) / 10,
      avg_latency: Math.round(avgLatency * 100) / 100,
      total_input_tokens: totalIn,
      total_output_tokens: totalOut,
      total_cost_usd: Math.round(totalCost * 1e5) / 1e5,
      prompt_chars: candidateMeta[cid]?.chars ?? 0,
      budget_verified: budgetVerified,
      budget_limits: candidateMeta[cid]?.budgetLimits ?? {}
    });
  }
  const order = (id) => id === "champion" ? 0 : id === "bare" ? 1 : 2;
  summaries.sort((a, b) => order(a.id) - order(b.id) || a.id.localeCompare(b.id));
  return summaries;
}
async function cmdArena(args) {
  if (args.models && args.models.trim()) {
    const targets = args.models.split(",").map((t) => t.trim()).filter(Boolean);
    const modelConcurrency = Math.min(targets.length, 3);
    const codes = await runPool(targets, modelConcurrency, async (target) => {
      const [cliAndModel, eff = ""] = target.split("@");
      const [targetCli, targetModel = ""] = cliAndModel.split(":");
      return await cmdArena({
        ...args,
        models: "",
        cli: targetCli || args.cli,
        model: targetModel === "default" ? "" : targetModel || args.model,
        effort: eff || args.effort
      });
    });
    return codes.find((c) => c !== 0) ?? 0;
  }
  const assetDir = path8.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const metaPath = path8.join(assetDir, "meta.yaml");
  if (!isFile(metaPath)) {
    console.error(`Error: missing ${metaPath}`);
    return 1;
  }
  const meta = parseYamlMapping(metaPath);
  const cfg = parseYamlMapping(paths.configPath);
  const pricing = parseYamlMapping(paths.pricingPath);
  const split = args.split || "holdout";
  const suitePath = path8.join(assetDir, "evals", `${split}.yaml`);
  if (!isFile(suitePath)) {
    console.error(`Error: eval suite not found: ${suitePath}`);
    return 1;
  }
  const cases = parseEvalCasesYaml(suitePath);
  if (cases.length === 0) {
    console.error(`Error: eval suite '${suitePath}' has 0 cases.`);
    return 1;
  }
  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion file not found for '${args.name}'`);
    return 1;
  }
  const allCandidates = {
    champion: championPath,
    bare: null,
    ...candidateEntries(assetDir)
  };
  let selectedIds = Object.keys(allCandidates);
  if (args.candidates) {
    const wanted = new Set(args.candidates.split(",").map((s) => s.trim()).filter(Boolean));
    selectedIds = selectedIds.filter((id) => wanted.has(id));
  }
  if (selectedIds.length === 0) {
    console.error("Error: no matching candidates selected.");
    return 1;
  }
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim().toLowerCase();
  if (effort && !VALID_EFFORTS.includes(effort)) {
    console.error(`Error: invalid effort '${effort}'`);
    return 1;
  }
  const jobs = Math.max(1, args.jobs || Number(process.env.SKILL_WALKER_JOBS || cfg.default_jobs || DEFAULT_JOBS));
  const budget = Budget.fromMeta(meta);
  console.log(
    `Arena [${args.name}] split=${split} backend=${resolved.mode}${resolved.cli ? `(${resolved.cli})` : resolved.apiProvider ? `(${resolved.apiProvider.provider})` : ""} model=${model || "default"} cases=${cases.length} candidates=${selectedIds.join(",")}`
  );
  if (args.dryRun) {
    console.log(`[dry-run] Would evaluate ${cases.length} case(s) x ${selectedIds.length} candidate(s) (jobs=${jobs}).`);
    return 0;
  }
  if (resolved.mode === "host") {
    const jobItems = [];
    for (const cid of selectedIds) {
      const cPath = allCandidates[cid];
      const cText = cPath ? fs8.readFileSync(cPath, "utf-8") : "";
      for (const c of cases) {
        const caseId = String(c.id ?? "case");
        jobItems.push({
          item_id: `${cid}__${caseId}`,
          candidate: cid,
          case_id: caseId,
          prompt: buildGenerationPrompt(cid, cText, String(c.input ?? ""))
        });
      }
    }
    const manifest = createHostJob({
      asset: args.name,
      split,
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: jobItems
    });
    console.log(`
[host-mode] Created host-agent evaluation job: ${manifest.job_id}`);
    console.log(`  Manifest : ${path8.join(paths.jobsDir, `${manifest.job_id}.json`)}`);
    console.log(`  Items    : ${manifest.items.length} prompt(s) (${selectedIds.join(", ")})`);
    console.log("  Next     : Execute each item via host subagent and submit in one shot:");
    console.log(`             skill-walker job submit-batch ${manifest.job_id} --file <results.json> --finalize`);
    console.log(`             (or per item: skill-walker job submit ${manifest.job_id} --item <item_id> --output "<text>")`);
    return 0;
  }
  if (resolved.mode === "none") {
    console.error(`Error: ${resolved.reason}`);
    return 1;
  }
  const cacheDir = path8.join(paths.homeDir, "cache");
  const cacheEnabled = !args.noCache && cfg.cache?.enabled !== false;
  const cacheTtl = Number(cfg.cache?.ttl_days ?? 14);
  const judgeCli = String(cfg.judge?.cli ?? "").trim() || cliName;
  const judgeModel = String(cfg.judge?.model ?? "").trim() || model;
  const judgeEffort = String(cfg.judge?.effort ?? "low").trim();
  const beforeInputs = promotionInputs(assetDir, suitePath);
  const beforeBundles = {};
  const candidateMeta = {};
  const candidateTexts = {};
  const candidateBundleMap = {};
  for (const cid of selectedIds) {
    const cPath = allCandidates[cid];
    if (cPath) {
      const text = fs8.readFileSync(cPath, "utf-8");
      candidateTexts[cid] = text;
      candidateBundleMap[cid] = bundleFiles(cPath);
      beforeBundles[cid] = bundleHashes(cPath);
      candidateMeta[cid] = { chars: text.length, budgetLimits: budget.toLimits() };
    } else {
      candidateTexts[cid] = "";
      candidateBundleMap[cid] = null;
      candidateMeta[cid] = { chars: 0, budgetLimits: budget.toLimits() };
    }
  }
  const judgeResolved = resolveBackend(cfg, args.backend ?? "", judgeCli);
  const tasks = [];
  for (const cid of selectedIds) {
    for (const caseObj of cases) {
      tasks.push({ cid, caseObj });
    }
  }
  const runId = historyId();
  args.arenaRunId = runId;
  const genItems = await runPool(tasks, jobs, async (task) => {
    const caseId = String(task.caseObj.id ?? "case");
    const caseInput = String(task.caseObj.input ?? "");
    const expected = String(task.caseObj.expected ?? "");
    const rubric = String(task.caseObj.rubric ?? "Matches expected behavior accurately and concisely");
    const cText = candidateTexts[task.cid] ?? "";
    const filesMap = candidateBundleMap[task.cid] ?? null;
    const prompt = buildGenerationPrompt(task.cid, cText, caseInput);
    let output = "";
    let latencySec = 0;
    let usage = {};
    let errMsg = "";
    const genKey = makeGenKey({
      cliName: resolved.cli ?? resolved.apiProvider?.provider ?? "api",
      model,
      effort,
      prompt,
      bundleFilesMap: filesMap,
      caseId,
      caseInput
    });
    const cachedGen = cacheEnabled ? loadCacheEntry(cacheDir, "gen", genKey, cacheTtl) : null;
    if (cachedGen && artifactsValid(cachedGen.usage?.artifacts)) {
      output = String(cachedGen.output ?? "");
      latencySec = toFloat(cachedGen.latency_sec);
      usage = cachedGen.usage ?? {};
    } else {
      const artifactDir = path8.join(paths.reportsDir, "artifacts", runId, task.cid, caseId);
      try {
        const { result } = await runModelPrompt(cfg, {
          backend: args.backend,
          cli: args.cli,
          resolved,
          prompt,
          timeoutSec: budget.timeout_sec,
          isolated: true,
          model,
          effort,
          workspaceFiles: filesMap,
          artifactDir,
          evaluation: true,
          allowTools: task.cid !== "bare",
          budget
        });
        output = result.text;
        latencySec = result.elapsedSec;
        usage = result.usage;
        if (cacheEnabled) {
          saveCacheEntry(cacheDir, "gen", genKey, { output, latency_sec: latencySec, usage });
        }
      } catch (err) {
        errMsg = err?.message ?? String(err);
      }
    }
    const judgeKey = errMsg ? "" : makeJudgeKey({
      judgeCli,
      judgeModel,
      judgeEffort,
      output,
      expected,
      rubric,
      artifacts: usage.artifacts
    });
    let score = 0;
    let pass = false;
    let reason = errMsg || "";
    let judged = Boolean(errMsg);
    if (!errMsg && cacheEnabled) {
      const cachedJudge = loadCacheEntry(cacheDir, "judge", judgeKey, cacheTtl);
      if (cachedJudge) {
        score = toFloat(cachedJudge.score);
        pass = Boolean(cachedJudge.pass);
        reason = String(cachedJudge.reason ?? "");
        judged = true;
      }
    }
    return {
      cid: task.cid,
      caseId,
      caseInput,
      expected,
      rubric,
      output,
      latencySec,
      usage,
      errMsg,
      judgeKey,
      score,
      pass,
      reason,
      judged
    };
  });
  const unjudgedByCase = /* @__PURE__ */ new Map();
  for (const item of genItems) {
    if (item.judged) continue;
    const list = unjudgedByCase.get(item.caseId) ?? [];
    list.push(item);
    unjudgedByCase.set(item.caseId, list);
  }
  const judgeSingle = async (item) => {
    const judgePrompt = `You are a strict, impartial evaluator. Score the response from 0 to 100.
Respond with RAW JSON ONLY: {"score": 0-100, "pass": true|false, "reason": "one-line reason"}

## Input
${item.caseInput}

## Expected
${item.expected}

## Rubric
${item.rubric}

## Model Output
${item.output.slice(0, 8e3)}
`;
    try {
      const { result: jRes } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: judgeCli,
        resolved: judgeResolved,
        prompt: judgePrompt,
        timeoutSec: 90,
        isolated: true,
        model: judgeModel,
        effort: judgeEffort,
        allowTools: false
      });
      const parsed = parseJudgeResponse(jRes.text);
      item.score = parsed.score;
      item.pass = parsed.pass;
      item.reason = parsed.reason;
      item.judged = true;
      if (cacheEnabled) saveCacheEntry(cacheDir, "judge", item.judgeKey, parsed);
    } catch (err) {
      item.errMsg = `Judge failed: ${err?.message ?? err}`;
      item.reason = item.errMsg;
      item.judged = true;
    }
  };
  await runPool([...unjudgedByCase.values()], jobs, async (group) => {
    if (group.length === 1) {
      await judgeSingle(group[0]);
      return;
    }
    const sample = group[0];
    const perCandCap = Math.max(2e3, Math.floor(14e3 / group.length));
    const outputsSection = group.map((item) => `### Candidate: ${item.cid}
${item.output.slice(0, perCandCap)}`).join("\n\n");
    const batchPrompt = `You are a strict, impartial evaluator. Score each candidate response independently from 0 to 100 against the Expected output and Rubric.
Respond with RAW JSON ONLY matching: {"results": {"<candidate_id>": {"score": 0-100, "pass": true|false, "reason": "one-line reason"}}}
Required candidate IDs: ${JSON.stringify(group.map((g) => g.cid))}

## Input
${sample.caseInput}

## Expected
${sample.expected}

## Rubric
${sample.rubric}

## Candidate Outputs
${outputsSection}
`;
    let parsedBatch = {};
    try {
      const { result: jRes } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: judgeCli,
        resolved: judgeResolved,
        prompt: batchPrompt,
        timeoutSec: 120,
        isolated: true,
        model: judgeModel,
        effort: judgeEffort,
        allowTools: false
      });
      parsedBatch = parseBatchJudgeResponse(jRes.text, group.map((g) => g.cid));
    } catch {
    }
    const missing = [];
    for (const item of group) {
      const hit = parsedBatch[item.cid];
      if (hit) {
        item.score = hit.score;
        item.pass = hit.pass;
        item.reason = hit.reason;
        item.judged = true;
        if (cacheEnabled) saveCacheEntry(cacheDir, "judge", item.judgeKey, hit);
      } else {
        missing.push(item);
      }
    }
    if (missing.length > 0) {
      await Promise.all(missing.map((m) => judgeSingle(m)));
    }
  });
  const details = genItems.map((item) => {
    const budgetCheck = budget.check(item.usage, item.latencySec, item.output);
    const costUsd = computeCostUsd(item.usage, model, pricing);
    return {
      candidate: item.cid,
      case_id: item.caseId,
      score: item.score,
      pass: !item.errMsg && item.pass,
      reason: item.reason,
      error: item.errMsg || void 0,
      output: item.output,
      latency_sec: Math.round(item.latencySec * 100) / 100,
      cost_usd: Math.round(costUsd * 1e5) / 1e5,
      usage: item.usage,
      artifacts: item.usage.artifacts ?? {},
      budget_check: budgetCheck
    };
  });
  const summaries = summarizeArenaResults(details, candidateMeta);
  const byId = new Map(summaries.map((s) => [s.id, s]));
  const champSum = byId.get("champion") ?? null;
  const bareSum = byId.get("bare") ?? null;
  const bVerdict = bareVerdict(champSum?.avg_score, bareSum?.avg_score);
  const afterInputs = promotionInputs(assetDir, suitePath);
  const inputsChanged = JSON.stringify(beforeInputs) !== JSON.stringify(afterInputs);
  const promotionGates = {};
  for (const cid of selectedIds) {
    if (!cid.startsWith("challenger_")) continue;
    const cPath = allCandidates[cid];
    if (!cPath) continue;
    const cCheck = checkContract(assetDir, cPath, championPath);
    promotionGates[cid] = promotionGate(cCheck, byId.get(cid) ?? null, champSum, split);
  }
  const errorCount = details.filter((d) => Boolean(d.error)).length;
  const report = {
    run_id: runId,
    generated_at: (/* @__PURE__ */ new Date()).toISOString(),
    asset: args.name,
    split,
    engine: resolved.mode === "api" ? "api" : "cli",
    cli: cliName,
    model: model || "default",
    effort,
    verdict: bVerdict.badge,
    bare_delta: bVerdict.delta,
    promotion: Object.entries(promotionGates).filter(([, g]) => g.eligible).map(([id]) => id).join(", ") || "Keep Champion",
    summaries,
    details,
    promotion_gates: promotionGates,
    run_meta: { error_count: errorCount, backend: resolved.mode },
    evaluation: {
      promotion_inputs: beforeInputs,
      inputs_changed: inputsChanged,
      bundles: beforeBundles
    }
  };
  fs8.mkdirSync(paths.reportsDir, { recursive: true });
  const resultPath = path8.join(paths.reportsDir, `${args.name}-${split}-${cliName}-result.json`);
  writeJsonAtomically(resultPath, report);
  writeHistory("arena", runId, dashboardReport(report));
  const mdLines = [
    `# Arena Report: ${args.name} (${split})`,
    "",
    `- Verdict: **${bVerdict.badge}**`,
    `- Backend: \`${resolved.mode}\` (${cliName}, model=${model || "default"})`,
    "",
    "| Candidate | Avg Score | Passed | Latency | Chars | Budget |",
    "| --- | ---: | ---: | ---: | ---: | --- |",
    ...summaries.map(
      (s) => `| ${s.id} | ${s.avg_score.toFixed(1)} | ${s.passed}/${s.total} | ${s.avg_latency.toFixed(1)}s | ${s.prompt_chars} | ${s.budget_verified ? "OK" : "EST"} |`
    ),
    ""
  ];
  if (Object.keys(promotionGates).length > 0) {
    mdLines.push(gatesMarkdown(promotionGates));
  }
  const mdPath = path8.join(paths.reportsDir, `${args.name}-${split}-${cliName}-report.md`);
  fs8.writeFileSync(mdPath, mdLines.join("\n"), "utf-8");
  console.log(`
Verdict: ${bVerdict.badge}`);
  printTable(
    ["Candidate", "Avg Score", "Passed", "Errors", "Latency", "Chars"],
    summaries.map((s) => [
      s.id,
      s.avg_score.toFixed(1),
      `${s.passed}/${s.total}`,
      String(s.errors),
      `${s.avg_latency.toFixed(1)}s`,
      String(s.prompt_chars)
    ])
  );
  console.log(`
Saved: ${resultPath}`);
  return errorCount > 0 ? 1 : 0;
}

// src/pipelines/assets.ts
import fs11 from "node:fs";
import os5 from "node:os";
import path11 from "node:path";

// src/diagnosis/discover.ts
import crypto8 from "node:crypto";
import fs9 from "node:fs";
import os4 from "node:os";
import path9 from "node:path";
var DEFAULT_USAGE_DAYS = 30;
var DEFAULT_USAGE_SOURCES = [
  ["Antigravity", "~/.gemini/antigravity/brain", "antigravity"],
  ["Claude", "~/.claude/projects", "rglob_jsonl"],
  ["Codex", "~/.codex/sessions", "rglob_jsonl"]
];
var SKILL_PATH_USAGE_RE = /\/skills\/([a-z0-9][a-z0-9_-]*)\/SKILL\.md/g;
var SKILL_TOOL_USAGE_RE = /"skill"\s*:\s*"([a-z0-9][a-z0-9_-]*)"/g;
var MAX_SKILLS_PER_LINE = 3;
var DEFAULT_DISCOVER_DIRS = [
  "~/.agents/skills",
  "~/.claude/skills",
  "~/.codex/skills",
  "~/.gemini/skills",
  "~/.cursor/rules"
];
var PROJECT_DISCOVER_DIRS = [
  ".agents/skills",
  ".claude/skills",
  ".codex/skills",
  ".cursor/rules"
];
var BLOAT_BODY_LINES = 250;
var BLOAT_BODY_TOKENS = 2500;
var BLOAT_DESC_CHARS = 350;
var COLLISION_HIGH_THRESHOLD = 0.36;
var COLLISION_MEDIUM_THRESHOLD = 0.22;
var CONCEPT_NORMALIZE = {
  skills: "skill",
  "\uC2A4\uD0AC": "skill",
  "\uC5D0\uC774\uC804\uD2B8": "agent",
  agents: "agent",
  "\uD558\uB124\uC2A4": "harness",
  "\uD504\uB86C\uD504\uD2B8": "prompt",
  prompts: "prompt",
  "\uADDC\uCE59": "rule",
  "\uB8F0": "rule",
  rules: "rule",
  improving: "improve",
  improved: "improve",
  improvement: "improve",
  "\uAC1C\uC120": "improve",
  "\uAC1C\uC120\uC548": "improve",
  "\uC810\uC9C4": "improve",
  evals: "eval",
  eval: "eval",
  evaluate: "eval",
  evaluation: "eval",
  benchmark: "eval",
  benchmarks: "eval",
  "\uD3C9\uAC00": "eval",
  "\uD3C9\uAC00\uC14B": "eval",
  "\uAC80\uC99D": "verify",
  "\uBC18\uC601": "verify",
  optimize: "optimize",
  optimizing: "optimize",
  optimization: "optimize",
  "\uCD5C\uC801\uD654": "optimize",
  "\uB9AC\uD329\uD1A0\uB9C1": "refactor",
  "\uC7AC\uC124\uACC4": "redesign",
  redesigning: "redesign",
  modify: "edit",
  modifying: "edit",
  "\uC218\uC815": "edit",
  "\uC810\uAC80": "audit",
  "\uC9C4\uB2E8": "audit",
  auditing: "audit",
  critique: "audit",
  "\uC740\uD1F4": "retire",
  "\uB178\uD6C4\uD654": "stale",
  "\uC555\uCD95": "compress",
  "\uB2E4\uC774\uC5B4\uD2B8": "compress",
  interfaces: "ui",
  interface: "ui",
  frontend: "frontend",
  "front-end": "frontend",
  "\uD504\uB860\uD2B8\uC5D4\uB4DC": "frontend",
  "\uB514\uC790\uC778": "design",
  designing: "design",
  designed: "design",
  aesthetic: "design",
  aesthetics: "design",
  visual: "visual",
  "\uC2DC\uAC01": "visual",
  components: "component",
  component: "component",
  "\uCEF4\uD3EC\uB10C\uD2B8": "component",
  typography: "typography",
  "\uD0C0\uC774\uD3EC\uADF8\uB798\uD53C": "typography",
  layout: "layout",
  "\uB808\uC774\uC544\uC6C3": "layout",
  landing: "landing",
  dashboards: "dashboard",
  dashboard: "dashboard",
  websites: "web",
  website: "web",
  screens: "ui",
  screen: "ui",
  styling: "style",
  styles: "style",
  css: "css",
  html: "html",
  react: "react",
  diagrams: "diagram",
  diagram: "diagram",
  "\uB2E4\uC774\uC5B4\uADF8\uB7A8": "diagram",
  architecture: "architecture",
  "\uC544\uD0A4\uD14D\uCC98": "architecture",
  infra: "infra",
  "\uC778\uD504\uB77C": "infra",
  topology: "topology",
  stack: "stack",
  commits: "commit",
  commit: "commit",
  "\uCEE4\uBC0B": "commit",
  rebase: "git",
  amend: "git",
  git: "git",
  interview: "interview",
  "\uBA74\uC811": "interview",
  "\uAE30\uC220\uBA74\uC811": "interview",
  coding: "coding",
  "\uCF54\uB529": "coding",
  "\uCF54\uD14C": "coding",
  "\uC54C\uACE0\uB9AC\uC998": "algorithm",
  algorithm: "algorithm",
  "\uB77C\uC774\uBE0C\uCF54\uB529": "livecoding",
  "\uBB38\uC11C": "doc",
  docs: "doc",
  "\uAE00\uC4F0\uAE30": "writing",
  writing: "writing",
  "\uBC88\uC5ED": "translate",
  "\uD14C\uC2A4\uD2B8": "test",
  tests: "test",
  testing: "test",
  "\uB514\uBC84\uAE45": "debug",
  debugging: "debug"
};
var STOPWORDS = /* @__PURE__ */ new Set([
  "a",
  "an",
  "the",
  "and",
  "or",
  "but",
  "for",
  "of",
  "to",
  "in",
  "on",
  "at",
  "by",
  "as",
  "with",
  "from",
  "into",
  "about",
  "over",
  "after",
  "before",
  "between",
  "through",
  "is",
  "are",
  "was",
  "were",
  "be",
  "been",
  "being",
  "have",
  "has",
  "had",
  "do",
  "does",
  "can",
  "could",
  "will",
  "would",
  "should",
  "may",
  "might",
  "must",
  "shall",
  "this",
  "that",
  "these",
  "those",
  "it",
  "its",
  "they",
  "them",
  "their",
  "you",
  "your",
  "user",
  "users",
  "when",
  "where",
  "what",
  "how",
  "why",
  "which",
  "who",
  "use",
  "used",
  "using",
  "uses",
  "want",
  "wants",
  "need",
  "needs",
  "help",
  "helps",
  "make",
  "making",
  "made",
  "create",
  "creating",
  "new",
  "existing",
  "other",
  "more",
  "all",
  "any",
  "each",
  "also",
  "only",
  "just",
  "not",
  "no",
  "dont",
  "don",
  "never",
  "based",
  "such",
  "like",
  "than",
  "then",
  "very",
  "well",
  "better",
  "best",
  "good",
  "run",
  "running",
  "work",
  "working",
  "tasks",
  "task",
  "tool",
  "tools",
  "file",
  "files",
  "code",
  "project",
  "system",
  "guide",
  "guidance",
  "build",
  "building",
  "scratch",
  "etc",
  "eg",
  "ie",
  "via",
  "per",
  "\uC0AC\uC6A9",
  "\uC0AC\uC6A9\uD55C\uB2E4",
  "\uC0AC\uC6A9\uD558\uC9C0",
  "\uC54A\uB294\uB2E4",
  "\uD55C\uB2E4",
  "\uD558\uB294",
  "\uD558\uACE0",
  "\uD558\uBA70",
  "\uD558\uC5EC",
  "\uC704\uD574",
  "\uC704\uD55C",
  "\uB300\uD55C",
  "\uD1B5\uD574",
  "\uAE30\uBC18",
  "\uACBD\uC6B0",
  "\uB54C",
  "\uB54C\uB9CC",
  "\uC2DC",
  "\uBC0F",
  "\uB610\uB294",
  "\uB4F1",
  "\uC218",
  "\uAC83",
  "\uC788\uB294",
  "\uC5C6\uB294",
  "\uC9C1\uC811",
  "\uD638\uCD9C",
  "\uC694\uCCAD",
  "\uC77C\uBC18",
  "\uB2E8\uC21C",
  "\uC791\uC5C5",
  "\uB3C4\uAD6C",
  "\uBA54\uD0C0",
  "\uC81C\uC548",
  "\uB9CC\uB4E4",
  "\uB9CC\uB4E0",
  "\uC791\uC131",
  "\uC0DD\uC131",
  "\uCC98\uB9AC",
  "\uC218\uD589",
  "\uAD00\uB828",
  "\uC804\uCCB4",
  "\uAE30\uBCF8",
  "\uC0AC\uC6A9\uC790",
  "\uC0AC\uC6A9\uC790\uAC00",
  "\uC6B0\uC120",
  "\uBC18\uB4DC\uC2DC",
  "\uBA3C\uC800",
  "\uC77D\uB294\uB2E4",
  "\uAE08\uC9C0",
  "\uC790\uB3D9",
  "\uD2B8\uB9AC\uAC70"
]);
var NEGATIVE_BOUNDARY_RE = /(사용하지\s*않|트리거\s*금지|적용하지\s*않|대상\s*외|not\s+for|do\s+not\s+use|don't\s+use|don’t\s+use|avoid\s+using|never\s+use)/i;
function parseSkillFrontmatter(text) {
  const stripped = text.replace(/^\ufeff/, "");
  if (!stripped.startsWith("---")) return [{}, stripped];
  const lines = stripped.split(/\r?\n/);
  let endIdx = -1;
  for (let i2 = 1; i2 < lines.length; i2++) {
    if (lines[i2].trim() === "---") {
      endIdx = i2;
      break;
    }
  }
  if (endIdx === -1) return [{}, stripped];
  const fmLines = lines.slice(1, endIdx);
  const body = lines.slice(endIdx + 1).join("\n").replace(/^\n+/, "");
  const data = {};
  let i = 0;
  while (i < fmLines.length) {
    const m = /^([A-Za-z0-9_-]+)\s*:\s*(.*)$/.exec(fmLines[i]);
    if (!m) {
      i++;
      continue;
    }
    const key = m[1].trim().toLowerCase();
    let val = m[2].trim();
    if (val === ">" || val === "|" || val === ">-" || val === "|-") {
      const block = [];
      i++;
      while (i < fmLines.length && (/^[ \t]/.test(fmLines[i]) || !fmLines[i].trim())) {
        if (fmLines[i].trim()) block.push(fmLines[i].trim());
        i++;
      }
      data[key] = block.join(" ").trim();
      continue;
    }
    if (val.startsWith('"') && val.endsWith('"') || val.startsWith("'") && val.endsWith("'")) {
      val = val.slice(1, -1);
    }
    data[key] = val.trim();
    i++;
  }
  return [data, body];
}
function estimateTokens(text) {
  if (!text) return 0;
  let koChars = 0;
  for (const ch of text) {
    const code = ch.charCodeAt(0);
    if (code >= 44032 && code <= 55203 || code >= 12592 && code <= 12687) {
      koChars++;
    }
  }
  const otherChars = text.length - koChars;
  return Math.max(1, Math.ceil(koChars * 0.7 + otherChars * 0.25));
}
function slugify(name) {
  let slug = name.trim().toLowerCase().replace(/[^a-z0-9_-]+/g, "-").replace(/^[-_]+|[-_]+$/g, "");
  if (!slug || !/^[a-z0-9]/.test(slug)) {
    slug = slug ? `skill-${slug}` : "skill";
  }
  return slug;
}
function resolvePathStr(raw) {
  if (!raw) return "";
  const expanded = expandHome(raw);
  try {
    return fs9.realpathSync(expanded);
  } catch {
    return path9.resolve(expanded);
  }
}
function dirBundleStats(skillFile) {
  const parent = path9.dirname(skillFile);
  let count = 0;
  let totalBytes = 0;
  const walk = (dir) => {
    let entries;
    try {
      entries = fs9.readdirSync(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      if (entry.name === "__pycache__" || entry.name === ".git" || entry.name === "node_modules") continue;
      const full = path9.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile()) {
        count++;
        try {
          totalBytes += fs9.statSync(full).size;
        } catch {
        }
      }
    }
  };
  walk(parent);
  return [count, totalBytes];
}
var KO_CONCEPT_KEYS = Object.entries(CONCEPT_NORMALIZE).filter(([k]) => /^[가-힣]+$/.test(k));
function extractTerms(name, description) {
  const raw = `${name.replace(/[-_]/g, " ")} ${description}`;
  let cleaned = raw.replace(
    /(?:not\s+for|do\s+not\s+use\s+for|don't\s+use\s+for|don’t\s+use\s+for)[^.\n]*/gi,
    " "
  );
  cleaned = cleaned.replace(
    /[^.\n]*(?:사용하지\s*않는다|적용하지\s*않는다|트리거\s*금지|대상\s*외)[^.\n]*/g,
    " "
  );
  const tokens = cleaned.match(/[A-Za-z][A-Za-z0-9+#-]{1,}|[가-힣]{2,}/g) ?? [];
  const concepts = /* @__PURE__ */ new Set();
  for (const tok of tokens) {
    const low = tok.toLowerCase().replace(/^-+|-+$/g, "");
    if (!low || STOPWORDS.has(low)) continue;
    if (/^[가-힣]+$/.test(low)) {
      let matchedKo = false;
      for (const [koKey, norm2] of KO_CONCEPT_KEYS) {
        if (low === koKey || low.startsWith(koKey)) {
          concepts.add(norm2);
          matchedKo = true;
        }
      }
      if (matchedKo) continue;
      const stem = low.replace(
        /(에서|으로|에게|부터|까지|처럼|보다|의|을|를|은|는|이|가|에|와|과|도|로|만)$/,
        ""
      );
      if (stem.length >= 2 && !STOPWORDS.has(stem)) {
        concepts.add(CONCEPT_NORMALIZE[stem] ?? stem);
      }
      continue;
    }
    const norm = CONCEPT_NORMALIZE[low] ?? low;
    if (!STOPWORDS.has(norm) && norm.length >= 2) {
      concepts.add(norm);
      if (low.includes("-")) {
        for (const sub of low.split("-")) {
          const subNorm = CONCEPT_NORMALIZE[sub] ?? sub;
          if (subNorm.length >= 2 && !STOPWORDS.has(subNorm)) {
            concepts.add(subNorm);
          }
        }
      }
    }
  }
  return concepts;
}
function discoverSkills(searchDirs, registeredAssets) {
  const dirsToScan = searchDirs && searchDirs.length > 0 ? [...searchDirs] : [...DEFAULT_DISCOVER_DIRS];
  const regByName = /* @__PURE__ */ new Map();
  const regByResolved = /* @__PURE__ */ new Map();
  for (const asset of registeredAssets) {
    const aname = String(asset.name ?? "").trim();
    const src = String(asset.source_path ?? "").trim();
    if (aname) regByName.set(aname, asset);
    if (src) regByResolved.set(resolvePathStr(src), asset);
  }
  const seenResolved = /* @__PURE__ */ new Set();
  const seenByName = /* @__PURE__ */ new Map();
  const scannedDirs = [];
  const skills = [];
  const duplicateCopies = [];
  const matchedRegNames = /* @__PURE__ */ new Set();
  const homeDir = os4.homedir();
  for (const rawDir of dirsToScan) {
    const root = expandHome(rawDir);
    if (!isDir(root)) continue;
    let entries;
    try {
      entries = fs9.readdirSync(root, { withFileTypes: true }).sort((a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase()));
    } catch {
      continue;
    }
    scannedDirs.push(root);
    for (const entry of entries) {
      if (entry.name.startsWith(".") || entry.name.startsWith("_")) continue;
      const entryPath = path9.join(root, entry.name);
      let itemKind = "skill";
      let skillMd = path9.join(entryPath, "SKILL.md");
      if (isFile(skillMd)) {
      } else if (path9.basename(root) === "rules" && isFile(entryPath) && [".mdc", ".md"].includes(path9.extname(entry.name).toLowerCase())) {
        skillMd = entryPath;
        itemKind = "rule";
      } else {
        continue;
      }
      const resolved = resolvePathStr(skillMd);
      if (seenResolved.has(resolved)) continue;
      seenResolved.add(resolved);
      let text;
      try {
        text = fs9.readFileSync(skillMd, "utf-8");
      } catch {
        continue;
      }
      const [fm, body] = parseSkillFrontmatter(text);
      const fallbackName = itemKind === "rule" ? path9.parse(entry.name).name : entry.name;
      const rawName = fm.name || fallbackName;
      const slug = slugify(rawName);
      let description = fm.description || "";
      if (!description) {
        for (const ln of body.split(/\r?\n/)) {
          const s = ln.trim();
          if (s && !s.startsWith("#")) {
            description = s.slice(0, 200);
            break;
          }
        }
      }
      const regMatch = regByResolved.get(resolved) ?? regByName.get(slug) ?? regByName.get(entry.name);
      const status = regMatch ? "registered" : "unregistered";
      const displayName = regMatch ? String(regMatch.name) : slug;
      if (regMatch) matchedRegNames.add(displayName);
      let portableSrc = skillMd;
      if (skillMd.startsWith(homeDir + path9.sep)) {
        portableSrc = `~/${path9.relative(homeDir, skillMd).split(path9.sep).join("/")}`;
      }
      const contentSha = crypto8.createHash("sha256").update(text, "utf-8").digest("hex").slice(0, 12);
      if (seenByName.has(displayName)) {
        const primary = seenByName.get(displayName);
        duplicateCopies.push({
          name: displayName,
          primary_path: primary.source_path,
          duplicate_path: portableSrc,
          content_differs: primary.content_sha !== contentSha,
          primary_tokens: primary.body_tokens,
          duplicate_tokens: estimateTokens(text)
        });
        continue;
      }
      const linesCount = text.split(/\r?\n/).length;
      const bodyTokens = estimateTokens(text);
      const descTokens = estimateTokens(`${displayName}: ${description}`);
      const [fileCount, bundleBytes] = dirBundleStats(skillMd);
      const rec = {
        name: displayName,
        slug,
        kind: itemKind,
        description,
        source_path: portableSrc,
        resolved_path: resolved,
        content_sha: contentSha,
        status,
        lines: linesCount,
        bytes: Buffer.byteLength(text, "utf-8"),
        body_tokens: bodyTokens,
        desc_tokens: descTokens,
        desc_chars: description.length,
        has_negative_boundary: NEGATIVE_BOUNDARY_RE.test(description),
        bundle_files: fileCount,
        bundle_bytes: bundleBytes
      };
      seenByName.set(displayName, rec);
      skills.push(rec);
    }
  }
  const missingSources = [];
  const unreadableSources = [];
  for (const asset of registeredAssets) {
    const aname = String(asset.name ?? "").trim();
    if (!aname || matchedRegNames.has(aname)) continue;
    const src = String(asset.source_path ?? "").trim();
    const resolved = src ? resolvePathStr(src) : "";
    let exists = false;
    let unreadable = false;
    let text = "";
    let description = String(asset.description ?? "").trim();
    if (resolved) {
      try {
        exists = fs9.statSync(resolved).isFile();
        if (exists) {
          text = fs9.readFileSync(resolved, "utf-8");
          const [fm] = parseSkillFrontmatter(text);
          if (fm.description) description = fm.description;
        }
      } catch (err) {
        if (err?.code === "EACCES" || err?.code === "EPERM") {
          unreadable = true;
          exists = false;
        } else {
          exists = false;
        }
      }
    }
    const status = exists ? "registered" : unreadable ? "unreadable_source" : "missing_source";
    const [fileCount, bundleBytes] = exists && resolved ? dirBundleStats(resolved) : [0, 0];
    const rec = {
      name: aname,
      slug: slugify(aname),
      kind: String(asset.kind ?? "skill"),
      description,
      source_path: src,
      resolved_path: resolved,
      status,
      lines: text ? text.split(/\r?\n/).length : 0,
      bytes: text ? Buffer.byteLength(text, "utf-8") : 0,
      body_tokens: text ? estimateTokens(text) : 0,
      desc_tokens: estimateTokens(`${aname}: ${description}`),
      desc_chars: description.length,
      has_negative_boundary: NEGATIVE_BOUNDARY_RE.test(description),
      bundle_files: fileCount,
      bundle_bytes: bundleBytes
    };
    skills.push(rec);
    if (status === "missing_source") missingSources.push(rec);
    else if (status === "unreadable_source") unreadableSources.push(rec);
  }
  skills.sort((a, b) => String(a.name).toLowerCase().localeCompare(String(b.name).toLowerCase()));
  const unregistered = skills.filter((s) => s.status === "unregistered");
  return {
    scanned_dirs: scannedDirs,
    skills,
    unregistered,
    missing_sources: missingSources,
    unreadable_sources: unreadableSources,
    duplicate_copies: duplicateCopies
  };
}
function analyzePortfolio(searchDirs, registeredAssets) {
  const disc = discoverSkills(searchDirs, registeredAssets);
  const skills = disc.skills;
  const termMap = /* @__PURE__ */ new Map();
  const skillByName = /* @__PURE__ */ new Map();
  for (const s of skills) {
    skillByName.set(s.name, s);
    if (s.status !== "missing_source") {
      termMap.set(s.name, extractTerms(s.name, s.description));
    }
  }
  const activeNames = [...termMap.keys()].sort();
  const collisions = [];
  for (let i = 0; i < activeNames.length; i++) {
    for (let j = i + 1; j < activeNames.length; j++) {
      const a = activeNames[i];
      const b = activeNames[j];
      const ta = termMap.get(a);
      const tb = termMap.get(b);
      if (ta.size === 0 || tb.size === 0) continue;
      const shared = [...ta].filter((t) => tb.has(t)).sort();
      if (shared.length < 2) continue;
      const unionLen = (/* @__PURE__ */ new Set([...ta, ...tb])).size;
      const minLen = Math.min(ta.size, tb.size);
      const jaccard = unionLen ? shared.length / unionLen : 0;
      const overlap = minLen ? shared.length / minLen : 0;
      const score = Math.round((overlap * 0.55 + jaccard * 0.45) * 1e3) / 1e3;
      if (score < COLLISION_MEDIUM_THRESHOLD) continue;
      const severity = score >= COLLISION_HIGH_THRESHOLD ? "high" : "medium";
      const sa = skillByName.get(a);
      const sb = skillByName.get(b);
      const bothLack = !sa.has_negative_boundary && !sb.has_negative_boundary;
      const rec = severity === "high" ? "Strong role overlap. Merge them or add explicit non-trigger boundaries to both descriptions." : bothLack ? "Neither skill defines a non-trigger boundary. Add priority or exclusion rules to descriptions." : "Some keywords overlap. Verify description boundaries to prevent misrouting.";
      collisions.push({
        skill_a: a,
        skill_b: b,
        score,
        severity,
        shared_terms: shared.slice(0, 8),
        both_lack_boundary: bothLack,
        recommendation: rec
      });
    }
  }
  collisions.sort((a, b) => b.score - a.score || a.skill_a.localeCompare(b.skill_a) || a.skill_b.localeCompare(b.skill_b));
  const bloated = [];
  for (const s of skills) {
    if (s.status === "missing_source") continue;
    const reasons = [];
    if (s.lines >= BLOAT_BODY_LINES) reasons.push(`body ${s.lines} lines`);
    if (s.body_tokens >= BLOAT_BODY_TOKENS) reasons.push(`body ~${s.body_tokens.toLocaleString()} tok`);
    if (s.desc_chars >= BLOAT_DESC_CHARS) {
      reasons.push(`desc ${s.desc_chars} chars (always-on ~${s.desc_tokens} tok)`);
    }
    if (reasons.length > 0) {
      bloated.push({
        name: s.name,
        status: s.status,
        lines: s.lines,
        body_tokens: s.body_tokens,
        desc_chars: s.desc_chars,
        desc_tokens: s.desc_tokens,
        reasons
      });
    }
  }
  bloated.sort((a, b) => b.body_tokens - a.body_tokens || b.desc_tokens - a.desc_tokens || a.name.localeCompare(b.name));
  const activeSkills = skills.filter((s) => s.status === "registered" || s.status === "unregistered");
  const duplicateCopies = disc.duplicate_copies;
  const summary = {
    total_skills: skills.length,
    active_skills: activeSkills.length,
    registered_count: skills.filter((s) => s.status === "registered").length,
    unregistered_count: disc.unregistered.length,
    missing_source_count: disc.missing_sources.length,
    unreadable_source_count: disc.unreadable_sources.length,
    duplicate_copy_count: duplicateCopies.length,
    total_desc_tokens: activeSkills.reduce((acc, s) => acc + Number(s.desc_tokens || 0), 0),
    total_body_tokens: activeSkills.reduce((acc, s) => acc + Number(s.body_tokens || 0), 0),
    collision_count: collisions.length,
    high_collision_count: collisions.filter((c) => c.severity === "high").length,
    bloated_count: bloated.length
  };
  return {
    scanned_dirs: disc.scanned_dirs,
    skills,
    unregistered: disc.unregistered,
    missing_sources: disc.missing_sources,
    unreadable_sources: disc.unreadable_sources,
    duplicate_copies: duplicateCopies,
    collisions,
    bloated,
    summary
  };
}
function iterRecentLogFiles(root, mode, cutoffMs) {
  try {
    const st = fs9.statSync(root);
    if (!st.isDirectory()) return [[], "missing"];
  } catch (err) {
    if (err?.code === "EACCES" || err?.code === "EPERM") return [[], "permission_denied"];
    if (err?.code === "ENOENT") return [[], "missing"];
    return [[], "unreadable"];
  }
  const files = [];
  if (mode === "antigravity") {
    let entries;
    try {
      entries = fs9.readdirSync(root, { withFileTypes: true });
    } catch (err) {
      return [[], err?.code === "EACCES" || err?.code === "EPERM" ? "permission_denied" : "unreadable"];
    }
    for (const entry of entries) {
      if (!entry.isDirectory()) continue;
      const transcript = path9.join(root, entry.name, ".system_generated", "logs", "transcript.jsonl");
      try {
        const st = fs9.statSync(transcript);
        if (st.isFile() && st.mtimeMs >= cutoffMs) files.push({ path: transcript, mtimeMs: st.mtimeMs, size: st.size });
      } catch {
      }
    }
    return [files, "ok"];
  }
  const walk = (dir) => {
    let entries;
    try {
      entries = fs9.readdirSync(dir, { withFileTypes: true });
    } catch {
      return;
    }
    for (const entry of entries) {
      const full = path9.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (entry.isFile() && entry.name.endsWith(".jsonl")) {
        try {
          const st = fs9.statSync(full);
          if (st.mtimeMs >= cutoffMs) files.push({ path: full, mtimeMs: st.mtimeMs, size: st.size });
        } catch {
        }
      }
    }
  };
  walk(root);
  return [files, "ok"];
}
function scanLineForSkills(line, seenInSession) {
  if (line.includes("/skills/")) {
    const matches = /* @__PURE__ */ new Set();
    for (const m of line.matchAll(SKILL_PATH_USAGE_RE)) matches.add(m[1]);
    if (matches.size > 0 && matches.size <= MAX_SKILLS_PER_LINE) {
      for (const x of matches) seenInSession.add(x);
    }
  }
  if (line.includes('"skill"')) {
    const matches = /* @__PURE__ */ new Set();
    for (const m of line.matchAll(SKILL_TOOL_USAGE_RE)) matches.add(m[1]);
    if (matches.size > 0 && matches.size <= MAX_SKILLS_PER_LINE) {
      for (const x of matches) seenInSession.add(x);
    }
  }
}
var STREAM_SCAN_THRESHOLD_BYTES = 4 * 1024 * 1024;
function scanLogFileForSkills(fpath, size) {
  const seenInSession = /* @__PURE__ */ new Set();
  if (size <= STREAM_SCAN_THRESHOLD_BYTES) {
    const content = fs9.readFileSync(fpath, "utf-8");
    for (const line of content.split(/\r?\n/)) {
      scanLineForSkills(line, seenInSession);
    }
    return [...seenInSession];
  }
  const fd = fs9.openSync(fpath, "r");
  const buf = Buffer.allocUnsafe(256 * 1024);
  let leftover = "";
  try {
    let bytesRead = 0;
    while ((bytesRead = fs9.readSync(fd, buf, 0, buf.length, null)) > 0) {
      const chunk = leftover + buf.toString("utf-8", 0, bytesRead);
      let start = 0;
      let nl = chunk.indexOf("\n", start);
      while (nl !== -1) {
        scanLineForSkills(chunk.slice(start, nl), seenInSession);
        start = nl + 1;
        nl = chunk.indexOf("\n", start);
      }
      leftover = chunk.slice(start);
    }
    if (leftover) scanLineForSkills(leftover, seenInSession);
  } finally {
    fs9.closeSync(fd);
  }
  return [...seenInSession];
}
function loadUsageIndex(indexPath) {
  try {
    if (!isFile(indexPath)) return {};
    const parsed = JSON.parse(fs9.readFileSync(indexPath, "utf-8"));
    if (parsed && parsed.v === 1 && parsed.files && typeof parsed.files === "object") {
      return parsed.files;
    }
  } catch {
  }
  return {};
}
function scanSkillUsage(skillNames = null, options = {}) {
  const windowDays = Math.max(1, Math.trunc(options.days ?? DEFAULT_USAGE_DAYS));
  const sources = options.sources ?? DEFAULT_USAGE_SOURCES;
  const cutoffMs = Date.now() - windowDays * 86400 * 1e3;
  const counts = {};
  const lastUsedTs = {};
  const sourceRows = [];
  let totalSessions = 0;
  const indexPath = path9.join(paths.homeDir, "cache", "usage-index.json");
  const cachedIndex = loadUsageIndex(indexPath);
  const nextIndex = {};
  let indexDirty = false;
  for (const [label, rawRoot, mode] of sources) {
    const root = expandHome(rawRoot);
    const [files, status] = iterRecentLogFiles(root, mode, cutoffMs);
    sourceRows.push({ name: label, status, sessions: files.length });
    if (status !== "ok") continue;
    totalSessions += files.length;
    for (const info of files) {
      let skills;
      const prev = cachedIndex[info.path];
      if (prev && prev.size === info.size && prev.mtimeMs === info.mtimeMs && Array.isArray(prev.skills)) {
        skills = prev.skills;
      } else {
        try {
          skills = scanLogFileForSkills(info.path, info.size);
        } catch {
          continue;
        }
        indexDirty = true;
      }
      nextIndex[info.path] = { size: info.size, mtimeMs: info.mtimeMs, skills };
      for (const sname of skills) {
        counts[sname] = (counts[sname] ?? 0) + 1;
        if (info.mtimeMs > (lastUsedTs[sname] ?? 0)) lastUsedTs[sname] = info.mtimeMs;
      }
    }
  }
  if (indexDirty || Object.keys(cachedIndex).length !== Object.keys(nextIndex).length) {
    try {
      writeJsonAtomically(indexPath, { v: 1, files: nextIndex });
    } catch {
    }
  }
  const lastUsed = {};
  for (const [sname, ts] of Object.entries(lastUsedTs)) {
    lastUsed[sname] = new Date(ts).toISOString().slice(0, 10);
  }
  const unusedSkills = skillNames && totalSessions > 0 ? [...new Set(skillNames)].filter((s) => (counts[s] ?? 0) === 0).sort() : [];
  const partial = sourceRows.some((r) => r.status === "permission_denied" || r.status === "unreadable");
  return {
    days: windowDays,
    counts,
    last_used: lastUsed,
    sources: sourceRows,
    total_sessions: totalSessions,
    unused_skills: unusedSkills,
    partial
  };
}

// src/reports/terminal.ts
function bar(pct, width = 10) {
  const filled = Math.max(0, Math.min(width, Math.round(pct / 100 * width)));
  return "\u2588".repeat(filled) + "\u2591".repeat(width - filled);
}
var STATE_ICON = {
  awake: "\u{1F7E2}",
  heavy: "\u{1F7E1}",
  asleep: "\u{1F634}",
  friction: "\u{1F525}"
};
function printSleepDiagnosisCard(portfolio, sleep) {
  const summary = portfolio.summary ?? {};
  console.log("skill-walker \u2014 don't sleep. use skill-walker.\n");
  console.log(`  ${sleep.headline}`);
  if (sleep.total > 0) {
    const awakeBar = bar(sleep.awake_pct, 10);
    const nonAwakeBar = bar(sleep.asleep_or_heavy_pct, 10);
    console.log(
      `  Awake ${awakeBar} ${sleep.awake_pct}% (${sleep.counts.awake})  \u2502  Asleep/Heavy/Friction ${nonAwakeBar} ${sleep.asleep_or_heavy_pct}% (\u{1F634} ${sleep.counts.asleep} \xB7 \u{1F525} ${sleep.counts.friction} \xB7 \u{1F7E1} ${sleep.counts.heavy})`
    );
  }
  const totalDesc = Number(summary.total_desc_tokens ?? 0);
  const totalBody = Number(summary.total_body_tokens ?? 0);
  const reclaimNote = sleep.reclaimable_desc_tokens > 0 ? ` (\uC815\uB9AC\uD558\uBA74 AI\uAC00 \uB9E4\uBC88 \uC77D\uB294 \uBD84\uB7C9 -${sleep.reclaimable_pct}% \uC904\uC5B4\uB4E6)` : "";
  console.log(
    `  AI\uAC00 \uB9E4\uBC88 \uBBF8\uB9AC \uC77D\uB294 \uC2A4\uD0AC \uC694\uC57D: ~${totalDesc.toLocaleString()} \uD1A0\uD070${reclaimNote}`
  );
  if ((portfolio.scanned_dirs ?? []).length > 0) {
    console.log(`  \uD655\uC778\uD55C \uD3F4\uB354: ${portfolio.scanned_dirs.join(", ")}`);
  }
  if (sleep.priorities.length > 0) {
    console.log("\n[\uC815\uB9AC\uD558\uBA74 \uC88B\uC740 \uC2A4\uD0AC]");
    const rows = sleep.priorities.slice(0, 8).map((item, idx) => [
      `${idx + 1}. ${STATE_ICON[item.state]} ${item.name}`,
      item.reasons.join(" \xB7 "),
      item.action
    ]);
    printTable(["\uC2A4\uD0AC", "\uC65C \uC815\uB9AC\uD560\uAE4C?", "\uCD94\uCC9C \uD589\uB3D9"], rows);
  }
  const unreg = portfolio.unregistered ?? [];
  if (unreg.length > 0) {
    console.log("\n[\uBBF8\uB4F1\uB85D \uB85C\uCEEC \uC2A4\uD0AC]");
    printTable(
      ["Skill", "Lines", "Est. tokens", "Path"],
      unreg.map((s) => [s.name, String(s.lines), `~${Number(s.body_tokens).toLocaleString()}`, s.source_path])
    );
  }
  const missing = portfolio.missing_sources ?? [];
  if (missing.length > 0) {
    console.log("\n[\uC6D0\uBCF8 \uD30C\uC77C \uB204\uB77D (\uC740\uD1F4 \uB300\uC0C1)]");
    printTable(
      ["Asset", "Recorded path"],
      missing.map((m) => [m.name, m.source_path || "-"])
    );
  }
  const dups = portfolio.duplicate_copies ?? [];
  if (dups.length > 0) {
    console.log("\n[\uACBD\uB85C \uAC04 \uC911\uBCF5 \uBCF5\uC0AC\uBCF8 (\uB4DC\uB9AC\uD504\uD2B8)]");
    printTable(
      ["Skill", "Status", "Primary path", "Duplicate path"],
      dups.map((d) => [
        d.name,
        d.content_differs ? "diverged (drift)" : "identical (symlink recommended)",
        d.primary_path,
        d.duplicate_path
      ])
    );
  }
  const usage = portfolio.usage ?? {};
  if ((usage.total_sessions ?? 0) > 0) {
    const days = Number(usage.days ?? 30);
    const sources = usage.sources ?? [];
    const okParts = sources.filter((s) => s.status === "ok" && s.sessions > 0).map((s) => `${s.name} ${s.sessions}`);
    const denied = sources.filter((s) => s.status === "permission_denied" || s.status === "unreadable").map((s) => String(s.name));
    let note = `${okParts.join(" \xB7 ")} sessions`;
    if (denied.length > 0) note += ` (${denied.join(", ")} skipped: access restricted)`;
    console.log(`
[\uB85C\uCEEC \uC0AC\uC6A9 \uAE30\uB85D (\uCD5C\uADFC ${days}\uC77C)] ${note}`);
  }
}

// src/pipelines/promotion.ts
import fs10 from "node:fs";
import path10 from "node:path";
function findLatestHoldoutReport(assetName) {
  if (!isDir(paths.reportsDir)) return null;
  const prefix = `${assetName}-holdout-`;
  const suffix = "-result.json";
  const matches = fs10.readdirSync(paths.reportsDir).filter((f) => f.startsWith(prefix) && f.endsWith(suffix)).map((f) => path10.join(paths.reportsDir, f)).sort((a, b) => fs10.statSync(b).mtimeMs - fs10.statSync(a).mtimeMs);
  return matches[0] ?? null;
}
function resolveGateMode(meta, explicit = "", def = "strict") {
  const m = explicit.trim().toLowerCase();
  if (m === "fast" || m === "strict") return m;
  const mm = String(meta.mode ?? "").trim().toLowerCase();
  if (mm === "fast" || mm === "strict") return mm;
  return def;
}
function evaluateFastGate(champRow, candRow, contractStatus = "UNVERIFIED") {
  const badges = [];
  if (!champRow || !candRow) return [false, "Missing Champion or candidate holdout scorecard", badges];
  const total = Number(candRow.total ?? 0);
  const passed = Number(candRow.passed ?? 0);
  const errors = Number(candRow.errors ?? 0);
  if (total <= 0) return [false, "Holdout report has 0 evaluated cases", badges];
  if (errors > 0) return [false, `Candidate had ${errors} execution error(s)`, badges];
  if (passed < total) return [false, `Candidate passed ${passed}/${total} holdout cases (regression)`, badges];
  const cScore = Number(champRow.avg_score ?? 0);
  const tScore = Number(candRow.avg_score ?? 0);
  const cChars = Number(champRow.prompt_chars ?? 0);
  const tChars = Number(candRow.prompt_chars ?? 0);
  if (tScore < cScore) return [false, `Score regression (${tScore.toFixed(1)} < Champion ${cScore.toFixed(1)})`, badges];
  if (tScore === cScore && cChars > 0 && tChars > cChars) {
    return [false, `No score gain and longer prompt (${tChars} > ${cChars} chars)`, badges];
  }
  if (!candRow.budget_verified || !champRow.budget_verified) badges.push("estimated budget counters");
  if (contractStatus !== "PASS") badges.push(`contract ${contractStatus}`);
  if (total < 5) badges.push(`small holdout sample (${total})`);
  let reason = "PASS (fast mode: no holdout regression or errors)";
  if (badges.length > 0) reason += ` \xB7 warnings: ${badges.join(", ")}`;
  return [true, reason, badges];
}
function promotionDecision(report, assetDir, champion, candidate, candidateId, mode, contractCheck) {
  if (report.asset !== path10.basename(assetDir) || report.split !== "holdout") {
    return [false, "No current gated holdout Arena report", []];
  }
  const evidence = report.evaluation ?? {};
  const binding = evidence.promotion_inputs;
  const suite = path10.join(assetDir, "evals", "holdout.yaml");
  if (binding) {
    const bundles = evidence.bundles ?? {};
    if (evidence.inputs_changed || !isFile(suite) || JSON.stringify(binding) !== JSON.stringify(promotionInputs(assetDir, suite)) || JSON.stringify(bundles.champion) !== JSON.stringify(bundleHashes(champion)) || JSON.stringify(bundles[candidateId]) !== JSON.stringify(bundleHashes(candidate))) {
      return [false, "Arena inputs changed; rerun Arena", []];
    }
  } else {
    return [false, "Arena input binding missing; rerun Arena", []];
  }
  const check = contractCheck ?? checkContract(assetDir, candidate, champion);
  const summaries = report.summaries ?? [];
  const champRow = summaries.find((r) => r.id === "champion") ?? null;
  const candRow = summaries.find((r) => r.id === candidateId) ?? null;
  if (mode === "fast") {
    return evaluateFastGate(champRow, candRow, check.status);
  }
  const fresh = promotionGate(check, candRow, champRow, "holdout");
  const recorded = (report.promotion_gates ?? {})[candidateId] ?? {};
  if (!fresh.eligible) return [false, (fresh.reasons ?? []).join("; "), []];
  if (!fresh.snapshot || JSON.stringify(recorded.snapshot) !== JSON.stringify(fresh.snapshot)) {
    return [false, "Arena input binding missing or stale; rerun Arena", []];
  }
  return [true, "PASS (current verified evidence + matching gated holdout Arena)", []];
}
function simpleUnifiedDiff(before, after, fromName, toName) {
  if (before === after) return [];
  const a = before.split(/\r?\n/);
  const b = after.split(/\r?\n/);
  const lines = [`--- ${fromName}`, `+++ ${toName}`];
  const maxLen = Math.max(a.length, b.length);
  for (let i = 0; i < maxLen; i++) {
    if (a[i] === b[i]) continue;
    if (i < a.length) lines.push(`-${a[i]}`);
    if (i < b.length) lines.push(`+${b[i]}`);
  }
  return lines;
}
function updateLastVerified(metaPath, isoDate) {
  const text = fs10.readFileSync(metaPath, "utf-8");
  const updated = /^last_verified:.*$/m.test(text) ? text.replace(/^last_verified:.*$/m, `last_verified: "${isoDate}"`) : `${text.trimEnd()}
last_verified: "${isoDate}"
`;
  fs10.writeFileSync(metaPath, updated, "utf-8");
}
function cmdPromote(args) {
  const assetDir = path10.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const metaPath = path10.join(assetDir, "meta.yaml");
  if (!isFile(metaPath)) {
    console.error(`Error: missing ${metaPath}`);
    return 1;
  }
  const meta = parseYamlMapping(metaPath);
  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion file not found for '${args.name}'`);
    return 1;
  }
  const rawCand = args.candidate.trim();
  if (!/^challenger_[a-z0-9_-]+(?:\.md)?$/.test(rawCand)) {
    console.error("Error: expected a local challenger_<name> candidate");
    return 1;
  }
  const candId = rawCand.endsWith(".md") ? rawCand.slice(0, -3) : rawCand;
  const pkgEntry = path10.join(assetDir, "candidates", candId, "SKILL.md");
  const fileEntry = path10.join(assetDir, "candidates", `${candId}.md`);
  const candPath = isFile(pkgEntry) ? pkgEntry : fileEntry;
  if (!isFile(candPath)) {
    console.error(`Error: candidate file not found: ${candPath}`);
    return 1;
  }
  const champText = fs10.readFileSync(championPath, "utf-8");
  const candText = fs10.readFileSync(candPath, "utf-8");
  const deltaPct = champText.length > 0 ? (candText.length - champText.length) / champText.length * 100 : 0;
  console.log(`Promotion preview: ${args.name} <- ${candId}`);
  console.log(`  Champion : ${championPath} (${champText.split(/\r?\n/).length} lines / ${champText.length} chars)`);
  console.log(
    `  Candidate: ${candPath} (${candText.split(/\r?\n/).length} lines / ${candText.length} chars, ${deltaPct >= 0 ? "+" : ""}${deltaPct.toFixed(1)}%)`
  );
  const mode = resolveGateMode(meta, args.mode ?? "", "strict");
  const contractCheck = checkContract(assetDir, candPath, championPath);
  let applyAllowed = false;
  let gateReason = "No current gated holdout Arena report";
  const latestReport = findLatestHoldoutReport(args.name);
  let rep = {};
  if (latestReport) {
    rep = loadJsonState(latestReport);
    console.log(`  Mode     : ${mode}`);
    console.log(`  Report   : ${path10.basename(latestReport)}`);
    const [ok, reason] = promotionDecision(rep, assetDir, championPath, candPath, candId, mode, contractCheck);
    applyAllowed = ok;
    gateReason = reason;
  } else {
    console.log("  Report   : none (run arena --split holdout first)");
  }
  console.log(`  Gate     : ${gateReason}`);
  console.log(gatesMarkdown({ [candId]: { ...contractCheck, eligible: applyAllowed } }));
  const beforeFiles = bundleFiles(championPath);
  let afterFiles = bundleFiles(candPath);
  if (!(MANIFEST in afterFiles)) {
    afterFiles = { [path10.basename(championPath)]: fs10.readFileSync(candPath) };
  }
  const diffLines = [];
  for (const name of Array.from(/* @__PURE__ */ new Set([...Object.keys(beforeFiles), ...Object.keys(afterFiles)])).sort()) {
    diffLines.push(
      ...simpleUnifiedDiff(
        (beforeFiles[name] ?? Buffer.alloc(0)).toString("utf-8"),
        (afterFiles[name] ?? Buffer.alloc(0)).toString("utf-8"),
        `champion/${name}`,
        `${candId}/${name}`
      )
    );
  }
  console.log("\n--- Changes (diff) ---");
  const maxLines = args.fullDiff ? diffLines.length : 80;
  for (const ln of diffLines.slice(0, maxLines)) console.log(ln);
  if (!args.fullDiff && diffLines.length > maxLines) {
    console.log(`... (${diffLines.length - maxLines} more lines; use --full-diff to view all)`);
  }
  if (!args.apply) {
    const modeFlag = mode === "fast" ? " --mode fast" : "";
    console.log("\n[preview] No files were modified.");
    console.log(`Back up and apply: ${WALKER_CMD} promote ${args.name} ${candId}${modeFlag} --apply`);
    return 0;
  }
  if (applyAllowed) {
    const currentReport = findLatestHoldoutReport(args.name);
    const currentCheck = checkContract(assetDir, candPath, championPath);
    if (currentReport !== latestReport || JSON.stringify(currentReport ? loadJsonState(currentReport) : {}) !== JSON.stringify(rep) || JSON.stringify(currentCheck) !== JSON.stringify(contractCheck)) {
      applyAllowed = false;
      gateReason = "Inputs or evidence changed during preview; rerun promote";
    } else {
      const [ok, reason] = promotionDecision(rep, assetDir, championPath, candPath, candId, mode, currentCheck);
      applyAllowed = ok;
      gateReason = reason;
    }
  }
  if (!applyAllowed) {
    console.error(`
[blocked] Promotion denied: ${gateReason}`);
    return 2;
  }
  const stamp = (/* @__PURE__ */ new Date()).toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "");
  const backupDir = path10.join(paths.backupsDir, args.name);
  fs10.mkdirSync(backupDir, { recursive: true });
  const backupPath = path10.join(backupDir, `${stamp}-${path10.basename(championPath)}`);
  fs10.copyFileSync(championPath, backupPath);
  if (isFile(path10.join(path10.dirname(candPath), MANIFEST))) {
    const pkgBackup = path10.join(backupDir, `${stamp}-package`);
    installBundle(candPath, championPath, pkgBackup);
  } else {
    if (fs10.existsSync(path10.join(path10.dirname(championPath), MANIFEST))) {
      throw new Error("A packaged Champion requires a packaged challenger");
    }
    fs10.writeFileSync(championPath, candText, "utf-8");
  }
  updateLastVerified(metaPath, (/* @__PURE__ */ new Date()).toISOString().slice(0, 10));
  const eventId = historyId();
  writeHistory("promotion", eventId, {
    run_id: eventId,
    generated_at: (/* @__PURE__ */ new Date()).toISOString(),
    asset: args.name,
    candidate: candId,
    arena_run_id: rep.run_id ?? "",
    before: contractCheck.snapshot?.champion_bundle_sha256,
    after: bundleHashes(championPath)
  });
  args.onRefresh?.();
  console.log(`
[promoted] Applied ${candId} -> ${championPath}`);
  console.log(`  Backup   : ${backupPath}`);
  return 0;
}

// src/pipelines/assets.ts
function discoverDirsFromConfig(cfg, cliPaths, includeProject = false) {
  let base;
  if (cliPaths && cliPaths.length > 0) {
    base = cliPaths.map((p) => String(p).trim()).filter(Boolean);
  } else if (Array.isArray(cfg.discover?.paths) && cfg.discover.paths.length > 0) {
    base = cfg.discover.paths.map((p) => String(p).trim()).filter(Boolean);
  } else if (Array.isArray(cfg.discover_paths) && cfg.discover_paths.length > 0) {
    base = cfg.discover_paths.map((p) => String(p).trim()).filter(Boolean);
  } else {
    base = [...DEFAULT_DISCOVER_DIRS];
  }
  if (includeProject) {
    const cwd = process.cwd();
    for (const rel of PROJECT_DISCOVER_DIRS) {
      const cand = path11.join(cwd, rel);
      if (isDir(cand) && !base.includes(cand)) {
        base.push(cand);
      }
    }
  }
  return base;
}
function registeredAssetMetas() {
  return iterAssets().map((assetDir) => {
    const meta = parseYamlMapping(path11.join(assetDir, "meta.yaml"));
    return {
      name: path11.basename(assetDir),
      kind: String(meta.kind ?? "skill"),
      description: String(meta.description ?? ""),
      source_path: String(meta.source_path ?? "")
    };
  });
}
function loadBareDeltasForRegistered() {
  const deltas = {};
  for (const assetDir of iterAssets()) {
    const name = path11.basename(assetDir);
    const latest = findLatestHoldoutReport(name);
    if (!latest) continue;
    const rep = loadJsonState(latest);
    if (typeof rep.bare_delta === "number") {
      deltas[name] = rep.bare_delta;
    } else if (Array.isArray(rep.summaries)) {
      const champ = rep.summaries.find((s) => s.id === "champion");
      const bare = rep.summaries.find((s) => s.id === "bare");
      if (champ && bare && typeof champ.avg_score === "number" && typeof bare.avg_score === "number") {
        deltas[name] = Math.round((champ.avg_score - bare.avg_score) * 10) / 10;
      }
    }
  }
  return deltas;
}
function registerDiscoveredSkills(unregistered, dryRun = false) {
  const registered = [];
  if (unregistered.length === 0) return registered;
  if (!isDir(paths.templateDir)) {
    console.error(`Error: template directory not found (${paths.templateDir})`);
    return registered;
  }
  for (const item of unregistered) {
    const slug = String(item.slug || item.name || "").trim();
    if (!slug || !/^[a-z0-9][a-z0-9_-]*$/.test(slug)) continue;
    const target = path11.join(paths.assetsDir, slug);
    if (fs11.existsSync(target)) continue;
    registered.push(slug);
    if (dryRun) continue;
    fs11.cpSync(paths.templateDir, target, { recursive: true });
    const metaPath = path11.join(target, "meta.yaml");
    let metaText = fs11.readFileSync(metaPath, "utf-8");
    const sourcePath = String(item.source_path || `assets/${slug}/SKILL.md`);
    let description = String(item.description || `${slug} skill`).replace(/\n/g, " ").trim();
    if (description.length > 220) description = `${description.slice(0, 217).trimEnd()}...`;
    metaText = metaText.replaceAll("__NAME__", slug).replaceAll("__KIND__", String(item.kind || "skill")).replaceAll("__DESCRIPTION__", description.replace(/"/g, '\\"')).replaceAll("__SOURCE_PATH__", sourcePath.replace(/"/g, '\\"'));
    fs11.writeFileSync(metaPath, metaText, "utf-8");
    const placeholder = path11.join(target, "SKILL.md");
    if (!fs11.existsSync(placeholder)) {
      fs11.writeFileSync(placeholder, `# ${slug}

${description}
`, "utf-8");
    }
  }
  return registered;
}
function evaluateDiscoverCi(portfolio, opts = {}) {
  const violations = [];
  const highCollisions = (portfolio.collisions ?? []).filter((c) => c.severity === "high");
  if (highCollisions.length > 0) {
    const pairs = highCollisions.slice(0, 5).map((c) => `${c.skill_a} <-> ${c.skill_b} (${Number(c.score).toFixed(2)})`).join(", ");
    violations.push(`High-severity trigger collisions (${highCollisions.length}): ${pairs}`);
  }
  const divergedDups = (portfolio.duplicate_copies ?? []).filter((d) => d.content_differs);
  if (divergedDups.length > 0) {
    violations.push(`Diverged duplicate copies (${divergedDups.length}): ${divergedDups.slice(0, 5).map((d) => d.name).join(", ")}`);
  }
  const missing = portfolio.missing_sources ?? [];
  if (missing.length > 0) {
    violations.push(`Missing source files (${missing.length}): ${missing.slice(0, 5).map((m) => m.name).join(", ")}`);
  }
  if (opts.failOnBloat) {
    const bloated = portfolio.bloated ?? [];
    if (bloated.length > 0) {
      violations.push(`Bloated skills (${bloated.length}): ${bloated.slice(0, 5).map((b) => b.name).join(", ")}`);
    }
  }
  if (opts.maxDescTokens && opts.maxDescTokens > 0) {
    const totalDesc = Number(portfolio.summary?.total_desc_tokens ?? 0);
    if (totalDesc > opts.maxDescTokens) {
      violations.push(`Always-on description tokens exceeded: ~${totalDesc.toLocaleString()} > limit ${opts.maxDescTokens.toLocaleString()}`);
    }
  }
  return violations;
}
function holdoutHealth(assetDir, staleDays = 30) {
  const holdoutPath = path11.join(assetDir, "evals", "holdout.yaml");
  if (!isFile(holdoutPath)) {
    return { exists: false, count: 0, mtime_date: "", age_days: null, status: "missing", summary: "none [missing]" };
  }
  const mtimeMs = fs11.statSync(holdoutPath).mtimeMs;
  const mtimeDate = new Date(mtimeMs).toISOString().slice(0, 10);
  const ageDays = Math.max(0, Math.floor((Date.now() - mtimeMs) / 864e5));
  const raw = fs11.readFileSync(holdoutPath, "utf-8");
  const count = raw.split(/\r?\n/).filter((ln) => /^\s*-\s+id\s*:/.test(ln)).length;
  let status = "ok";
  let summary = `${count} cases (${ageDays}d)`;
  if (count === 0) {
    status = "empty";
    summary = "0 cases [empty]";
  } else if (count < 3) {
    status = "thin";
    summary = `${count} cases [thin] (${ageDays > staleDays ? `${ageDays}d [stale]` : `${ageDays}d`})`;
  } else if (ageDays > staleDays) {
    status = "stale";
    summary = `${count} cases (${ageDays}d [stale])`;
  }
  return { exists: true, count, mtime_date: mtimeDate, age_days: ageDays, status, summary };
}
function cmdDiscover(args) {
  const cfg = isFile(paths.configPath) ? parseYamlMapping(paths.configPath) : {};
  const searchDirs = discoverDirsFromConfig(cfg, args.paths, Boolean(args.includeProject));
  const portfolio = analyzePortfolio(searchDirs, registeredAssetMetas());
  const usageDays = Math.max(1, Number(cfg.usage_days ?? DEFAULT_USAGE_DAYS) || DEFAULT_USAGE_DAYS);
  const activeNames = (portfolio.skills ?? []).filter((s) => s.status === "registered" || s.status === "unregistered").map((s) => String(s.name));
  if (!args.ci) {
    portfolio.usage = scanSkillUsage(activeNames, { days: usageDays });
  }
  const sleep = classifyPortfolioSleep(portfolio, loadBareDeltasForRegistered());
  portfolio.sleep_diagnosis = sleep;
  let ciViolations = [];
  if (args.ci) {
    ciViolations = evaluateDiscoverCi(portfolio, {
      failOnBloat: Boolean(args.failOnBloat),
      maxDescTokens: Number(args.maxDescTokens ?? 0)
    });
    portfolio.ci = { passed: ciViolations.length === 0, violations: ciViolations };
  }
  if (args.jsonOut) {
    console.log(JSON.stringify(portfolio, null, 2));
    return args.ci && ciViolations.length > 0 ? 2 : 0;
  }
  printSleepDiagnosisCard(portfolio, sleep);
  if (args.ci) {
    if (ciViolations.length > 0) {
      console.log("\n[CI FAIL] Portfolio gate violations:");
      for (const v of ciViolations) console.log(`  - ${v}`);
      return 2;
    }
    console.log("\n[CI PASS] No high-severity collisions, diverged duplicates, or missing sources.");
    return 0;
  }
  const unreg = portfolio.unregistered ?? [];
  if (args.register) {
    const added = registerDiscoveredSkills(unreg, Boolean(args.dryRun));
    if (added.length === 0) {
      console.log("\nNo new unregistered skills to register.");
    } else if (args.dryRun) {
      console.log(`
[dry-run] Would register (${added.length}): ${added.join(", ")}`);
    } else {
      console.log(`
Registered ${added.length} skills: ${added.join(", ")}`);
      args.onRefresh?.();
    }
  } else if (unreg.length > 0) {
    const hasCfg = isFile(path11.join(paths.homeDir, "walker.yaml"));
    console.log(
      hasCfg ? `
Tip: run '${WALKER_CMD} discover --register' to track ${unreg.length} unregistered skills.` : `
Tip: run '${WALKER_CMD} setup' then '${WALKER_CMD} discover --register' to track ${unreg.length} unregistered skills.`
    );
  }
  return 0;
}
function cmdDoctor(args) {
  const nodeVer = process.versions.node;
  const major = Number(nodeVer.split(".")[0] ?? 0);
  const nodeOk = major >= 22;
  const installed = detectAllInstalledClis();
  const apis = detectApiProviders();
  const hostSession = detectHostAgentSession();
  const cfgPath = path11.join(paths.homeDir, "walker.yaml");
  const cfgExists = isFile(cfgPath);
  const cfg = cfgExists ? parseYamlMapping(cfgPath) : {};
  const resolved = resolveBackend(cfg);
  const searchDirs = discoverDirsFromConfig(cfg, void 0, true);
  const existingDirs = searchDirs.map((d) => expandHome(d)).filter((d) => isDir(d));
  const usage = scanSkillUsage(null, { days: DEFAULT_USAGE_DAYS });
  const canRunEvals = resolved.mode !== "none";
  const report = {
    node: { version: nodeVer, ok: nodeOk, min_required: "22.0.0" },
    backend: resolved,
    clis: {
      installed,
      host_detected: hostSession || null,
      configured_default: String(cfg.default_cli ?? "auto"),
      resolved: resolveDefaultCli(cfg)
    },
    api_providers: apis.map((a) => a.provider),
    home: {
      path: paths.homeDir,
      config_exists: cfgExists,
      assets_count: iterAssets().length
    },
    discover_dirs: { existing: existingDirs, total_checked: searchDirs.length },
    usage_logs: usage.sources,
    healthy: nodeOk && canRunEvals
  };
  if (args.jsonOut) {
    console.log(JSON.stringify(report, null, 2));
    return report.healthy ? 0 : 1;
  }
  console.log("skill-walker doctor \u2014 environment check\n");
  console.log(`  [${nodeOk ? "OK" : "FAIL"}] Node.js       : v${nodeVer} (Node 22+ LTS required)`);
  const cliList = Object.entries(installed).map(([k, v]) => `${k}(${v.source})`).join(", ");
  console.log(
    `  [${canRunEvals ? "OK" : "WARN"}] Model adapter : ${resolved.mode} \u2014 ${resolved.reason}` + (cliList ? ` \xB7 CLIs: [${cliList}]` : "")
  );
  if (apis.length > 0) {
    console.log(`  [OK] Direct APIs   : ${apis.map((a) => a.provider).join(", ")}`);
  }
  console.log(
    `  [${cfgExists ? "OK" : "INFO"}] Data home     : ${paths.homeDir} (${cfgExists ? `${report.home.assets_count} assets` : `not initialized (run '${WALKER_CMD} setup')`})`
  );
  console.log(
    `  [${existingDirs.length > 0 ? "OK" : "INFO"}] Skill folders : ${existingDirs.length} found` + (existingDirs.length > 0 ? ` (${existingDirs.slice(0, 4).join(", ")})` : "")
  );
  const logBits = usage.sources.map(
    (r) => r.status === "ok" ? `${r.name} ${r.sessions} sessions` : `${r.name} ${r.status}`
  );
  console.log(`  [INFO] Session logs  : ${logBits.join(" \xB7 ")}`);
  if (!canRunEvals) {
    console.log("\nNote: install claude/codex/agy CLI, run inside an agent desktop app, or set an API key to run evals.");
    console.log("      (Portfolio sleep diagnosis via `discover` works without any model backend.)");
    return 1;
  }
  console.log("\nReady to run.");
  return 0;
}
function cmdList() {
  const assets = iterAssets();
  if (assets.length === 0) {
    console.log(`No registered assets (${paths.assetsDir}).`);
    return 0;
  }
  const rows = assets.map((assetDir) => {
    const meta = parseYamlMapping(path11.join(assetDir, "meta.yaml"));
    const devCount = parseEvalCasesYaml(path11.join(assetDir, "evals", "dev.yaml")).length;
    const holdoutCount = parseEvalCasesYaml(path11.join(assetDir, "evals", "holdout.yaml")).length;
    return [
      String(meta.name ?? path11.basename(assetDir)),
      String(meta.kind ?? "unknown"),
      String(devCount),
      String(holdoutCount),
      String(meta.source_path ?? "-")
    ];
  });
  printTable(["Name", "Kind", "dev", "holdout", "Source"], rows);
  return 0;
}
function cmdStatus() {
  const assets = iterAssets();
  const patterns = isDir(paths.radarPatternsDir) ? fs11.readdirSync(paths.radarPatternsDir).filter((f) => f.endsWith(".md")).sort() : [];
  const reports = isDir(paths.reportsDir) ? fs11.readdirSync(paths.reportsDir).filter((f) => isFile(path11.join(paths.reportsDir, f)) && f !== ".gitkeep").sort() : [];
  const cfg = parseYamlMapping(paths.configPath);
  const holdoutStale = Number(cfg.holdout_stale_days ?? 30) || 30;
  const resolved = resolveBackend(cfg);
  console.log("skill-walker status \u2014 don't sleep. use skill-walker.");
  console.log(`  Engine repo    : ${ROOT_DIR}`);
  console.log(`  Data home      : ${paths.homeDir}`);
  console.log(`  Model adapter  : ${resolved.mode} (${resolved.reason})`);
  console.log(`  Assets         : ${assets.length}`);
  for (const assetDir of assets) {
    const meta = parseYamlMapping(path11.join(assetDir, "meta.yaml"));
    const hh = holdoutHealth(assetDir, holdoutStale);
    console.log(`    - ${path11.basename(assetDir)} (${meta.kind ?? "unknown"}) \u2014 holdout: ${hh.summary}`);
  }
  console.log(`  Pattern cards  : ${patterns.length}`);
  for (const p of patterns) console.log(`    - ${p}`);
  console.log(`  Reports        : ${reports.length} (latest 5)`);
  for (const r of reports.slice(-5)) console.log(`    - ${r}`);
  return 0;
}
function cmdInit(args) {
  const name = args.name.trim();
  if (!/^[a-z0-9][a-z0-9_-]*$/.test(name)) {
    console.error(`Error: invalid asset name '${name}'. Use lowercase letters, digits, '-', or '_'.`);
    return 1;
  }
  const target = path11.join(paths.assetsDir, name);
  if (fs11.existsSync(target)) {
    console.error(`Error: asset '${name}' already exists (${target})`);
    return 1;
  }
  if (!isDir(paths.templateDir)) {
    console.error(`Error: template directory not found (${paths.templateDir})`);
    return 1;
  }
  fs11.cpSync(paths.templateDir, target, { recursive: true });
  const metaPath = path11.join(target, "meta.yaml");
  const source = args.source || `assets/${name}/SKILL.md`;
  const description = args.description || `${name} ${args.kind}`;
  const metaText = fs11.readFileSync(metaPath, "utf-8").replaceAll("__NAME__", name).replaceAll("__KIND__", args.kind).replaceAll("__DESCRIPTION__", description.replace(/"/g, '\\"')).replaceAll("__SOURCE_PATH__", source.replace(/"/g, '\\"'));
  fs11.writeFileSync(metaPath, metaText, "utf-8");
  const placeholder = path11.join(target, "SKILL.md");
  if (!fs11.existsSync(placeholder)) {
    fs11.writeFileSync(placeholder, `# ${name}

${description}
`, "utf-8");
  }
  console.log(`Registered asset '${name}' (${args.kind}): ${target}`);
  return 0;
}
function cmdSetup(args) {
  let targetHome = paths.homeDir;
  if (!args.home && !(process.env.SKILL_WALKER_HOME ?? "").trim()) {
    targetHome = path11.resolve(path11.join(os5.homedir(), ".skill-walker"));
  }
  const detected = resolveBackend({ default_cli: "auto" });
  for (const sub of ["assets", "radar/patterns", "reports", "backups", "jobs"]) {
    fs11.mkdirSync(path11.join(targetHome, sub), { recursive: true });
  }
  const copies = [
    ["walker.yaml", path11.join(targetHome, "walker.yaml")],
    ["pricing.yaml", path11.join(targetHome, "pricing.yaml")],
    ["queries.yaml", path11.join(targetHome, "radar", "queries.yaml")],
    ["inbox.md", path11.join(targetHome, "radar", "inbox.md")],
    ["2026-12-26.md", path11.join(targetHome, "radar", "patterns", "2026-12-26.md")]
  ];
  const created = [];
  const skipped = [];
  for (const [srcName, dst] of copies) {
    const src = path11.join(BUNDLED_TEMPLATES_DIR, srcName);
    if (!isFile(src)) continue;
    if (fs11.existsSync(dst) && !args.force) {
      skipped.push(dst);
      continue;
    }
    fs11.mkdirSync(path11.dirname(dst), { recursive: true });
    let content = fs11.readFileSync(src, "utf-8");
    if (srcName === "walker.yaml") {
      content = content.replace(
        /^default_cli:.*$/m,
        "default_cli: auto  # auto (detect host/bundle/API) | claude | codex | antigravity"
      );
    }
    fs11.writeFileSync(dst, content, "utf-8");
    created.push(dst);
  }
  console.log(`Initialized skill-walker home: ${targetHome}`);
  console.log(`  Adapter : ${detected.mode} (${detected.reason})`);
  console.log(`  Created : ${created.length} files`);
  for (const f of created) console.log(`    + ${f}`);
  if (skipped.length > 0) {
    console.log(`  Skipped : ${skipped.length} existing files (use --force to overwrite)`);
  }
  console.log("\nNext steps:");
  console.log(`  1. ${WALKER_CMD} discover --register`);
  console.log(`  2. ${WALKER_CMD} view --print`);
  console.log(`  3. ${WALKER_CMD} walk --dry-run`);
  return 0;
}

// src/pipelines/evolution.ts
import fs12 from "node:fs";
import path12 from "node:path";
function latestRadarPattern() {
  if (!isDir(paths.radarPatternsDir)) return [null, ""];
  const files = fs12.readdirSync(paths.radarPatternsDir).filter((f) => f.endsWith(".md")).sort();
  if (files.length === 0) return [null, ""];
  const latest = path12.join(paths.radarPatternsDir, files[files.length - 1]);
  return [latest, fs12.readFileSync(latest, "utf-8")];
}
async function cmdEvolve(args) {
  const assetDir = path12.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const meta = parseYamlMapping(path12.join(assetDir, "meta.yaml"));
  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion not found for '${args.name}'`);
    return 1;
  }
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
  const tracks = (args.tracks || "a,b").split(",").map((t) => t.trim().toLowerCase()).filter((t) => t === "a" || t === "b");
  console.log(`Evolve [${args.name}] tracks=${tracks.join(",")} backend=${resolved.mode} (${cliName})`);
  if (args.dryRun) {
    console.log("[dry-run] Would generate candidates from Champion + dev.yaml (holdout strictly excluded).");
    return 0;
  }
  const championText = fs12.readFileSync(championPath, "utf-8");
  const devCases = parseEvalCasesYaml(path12.join(assetDir, "evals", "dev.yaml"));
  let contractCtx = "";
  try {
    const [, ctx] = loadContract(assetDir);
    contractCtx = ctx;
  } catch {
  }
  const candDir = path12.join(assetDir, "candidates");
  fs12.mkdirSync(candDir, { recursive: true });
  const devSnippet = JSON.stringify(devCases.slice(0, 10), null, 2);
  const buildTrackPrompt = (track) => {
    const goal = track === "a" ? "Track A (Incremental Diet): trim redundant prose, keep sharp trigger boundaries, preserve all required behaviors." : "Track B (Code-First Redesign): move deterministic logic (validation, parsing, formatting) into scripts/ and keep SKILL.md minimal.";
    return `You are evolving an AI agent skill under the Great Sleep principle (keep evals, shrink/sharpen prompts).
Goal: ${goal}
Respond with RAW JSON ONLY matching:
{"schema_version": 1, "files": {"SKILL.md": "...", "scripts/helper.mjs": "... (optional)"}}

## Current Champion
${championText}

## Dev Examples (holdout is strictly excluded)
${devSnippet}

` + (contractCtx ? `## Behavior Contract
${contractCtx}
` : "");
  };
  if (resolved.mode === "host") {
    const manifest = createHostJob({
      kind: "evolve",
      asset: args.name,
      split: "dev",
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: tracks.map((track) => {
        const candId = track === "a" ? "challenger_a" : "challenger_b";
        return { item_id: candId, candidate: candId, case_id: `track_${track}`, prompt: buildTrackPrompt(track) };
      })
    });
    console.log(`
[host-mode] Created host-agent evolve job: ${manifest.job_id}`);
    console.log(`  Manifest : ${path12.join(paths.jobsDir, `${manifest.job_id}.json`)}`);
    console.log(`  Next     : Submit each candidate with 'walker job submit ${manifest.job_id} --item <challenger_a|challenger_b> --output-file <path>' then 'walker job finalize ${manifest.job_id}'`);
    return 0;
  }
  await Promise.all(
    tracks.map(async (track) => {
      const candId = track === "a" ? "challenger_a" : "challenger_b";
      if (args.archiveExisting) {
        const prevDir = path12.join(candDir, candId);
        if (fs12.existsSync(prevDir)) {
          const archive = path12.join(candDir, "_archive", `${candId}-${Date.now()}`);
          fs12.mkdirSync(path12.dirname(archive), { recursive: true });
          fs12.renameSync(prevDir, archive);
        }
      }
      const prompt = buildTrackPrompt(track);
      console.log(`  Generating ${candId} (${track.toUpperCase()})...`);
      const { result } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: args.cli,
        resolved,
        prompt,
        timeoutSec: 180,
        isolated: true,
        model,
        effort,
        allowTools: false
      });
      let raw = result.text.trim();
      if (raw.startsWith("```")) {
        raw = raw.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
      }
      const targetDir = path12.join(candDir, candId);
      if (fs12.existsSync(targetDir)) fs12.rmSync(targetDir, { recursive: true, force: true });
      try {
        const written = writeGeneratedBundle(raw, targetDir);
        console.log(`  Wrote bundle: ${written}`);
      } catch {
        const mdOut = path12.join(candDir, `${candId}.md`);
        fs12.writeFileSync(mdOut, raw + "\n", "utf-8");
        console.log(`  Wrote candidate markdown: ${mdOut}`);
      }
    })
  );
  if (args.runArena) {
    return await cmdArena({
      name: args.name,
      split: "holdout",
      cli: args.cli,
      backend: args.backend,
      model,
      effort
    });
  }
  return 0;
}
async function cmdCritic(args) {
  const assetDir = path12.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found`);
    return 1;
  }
  const meta = parseYamlMapping(path12.join(assetDir, "meta.yaml"));
  const championPath = resolveChampionPath(assetDir, meta);
  if (!championPath) {
    console.error(`Error: Champion not found for '${args.name}'`);
    return 1;
  }
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  console.log(`Track C Design Critique [${args.name}] backend=${resolved.mode}`);
  if (args.dryRun) {
    console.log("[dry-run] Would critique Champion design (holdout excluded).");
    return 0;
  }
  const championText = fs12.readFileSync(championPath, "utf-8");
  const prompt = `You are a ruthless AI harness critic applying the Great Sleep principle.
Critique this skill: what parts are obsolete on modern frontier models, what should be deleted, and what deterministic logic should move to scripts/?

## Skill (${args.name})
${championText}
`;
  if (resolved.mode === "host") {
    const manifest = createHostJob({
      kind: "critic",
      asset: args.name,
      split: "dev",
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: [{ item_id: "critic", candidate: "champion", case_id: "critic", prompt }]
    });
    console.log(`[host-mode] Created host-agent critic job: ${manifest.job_id}`);
    return 0;
  }
  const { result } = await runModelPrompt(cfg, {
    backend: args.backend,
    cli: args.cli,
    prompt,
    timeoutSec: 120,
    isolated: true,
    model: (args.model || String(cfg.default_model ?? "")).trim(),
    effort: (args.effort || String(cfg.default_effort ?? "")).trim(),
    allowTools: false
  });
  fs12.mkdirSync(paths.reportsDir, { recursive: true });
  const outPath = path12.join(paths.reportsDir, `${args.name}-critic-${(/* @__PURE__ */ new Date()).toISOString().slice(0, 10)}.md`);
  fs12.writeFileSync(outPath, result.text + "\n", "utf-8");
  console.log(`Saved design critique: ${outPath}`);
  return 0;
}
async function cmdRadar(args) {
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const topic = (args.topic || "agent harness simplification and skill pruning").trim();
  console.log(`Radar [${topic}] backend=${resolved.mode}`);
  if (args.dryRun) {
    console.log("[dry-run] Would update radar pattern card.");
    return 0;
  }
  const prompt = `Summarize concise, actionable 2026 best practices for: ${topic}.
Focus on what prompt patterns modern models no longer need, and what deterministic guardrails still matter.
`;
  if (resolved.mode === "host") {
    const manifest = createHostJob({
      kind: "radar",
      asset: "radar",
      split: "radar",
      hostAgent: resolved.hostAgent ?? "host-agent",
      items: [{ item_id: "radar", candidate: "radar", case_id: "radar", prompt }]
    });
    console.log(`[host-mode] Created host-agent radar job: ${manifest.job_id}`);
    return 0;
  }
  const { result } = await runModelPrompt(cfg, {
    backend: args.backend,
    cli: args.cli,
    prompt,
    timeoutSec: 120,
    isolated: true,
    model: (args.model || String(cfg.default_model ?? "")).trim(),
    effort: (args.effort || String(cfg.default_effort ?? "")).trim(),
    allowTools: false
  });
  fs12.mkdirSync(paths.radarPatternsDir, { recursive: true });
  const cardPath = path12.join(paths.radarPatternsDir, `${(/* @__PURE__ */ new Date()).toISOString().slice(0, 10)}.md`);
  fs12.writeFileSync(cardPath, `# Radar Pattern Card (${(/* @__PURE__ */ new Date()).toISOString().slice(0, 10)})

Topic: ${topic}

${result.text}
`, "utf-8");
  console.log(`Saved radar card: ${cardPath}`);
  return 0;
}

// src/pipelines/review.ts
import fs14 from "node:fs";
import path14 from "node:path";

// src/core/traces.ts
import fs13 from "node:fs";
import path13 from "node:path";
var TraceError = class extends Error {
  constructor(message) {
    super(message);
    this.name = "TraceError";
  }
};
function loadTraceText(filePath, maxChars = 16e3) {
  const expanded = expandHome(filePath);
  if (!isFile(expanded)) {
    throw new TraceError(`Trace file not found: ${filePath}`);
  }
  const resolved = fs13.realpathSync(expanded);
  if (resolved.split(path13.sep).includes("evals") || path13.basename(resolved) === "holdout.yaml") {
    throw new TraceError(`Forbidden trace source: ${filePath}`);
  }
  const raw = fs13.readFileSync(resolved, "utf-8").trim();
  if (!raw) {
    throw new TraceError(`Trace file is empty: ${filePath}`);
  }
  return raw.slice(0, maxChars);
}
function extractFromJsonl(raw) {
  const lines = raw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  if (lines.length === 0) return null;
  const events = [];
  for (const ln of lines.slice(0, 200)) {
    if (!ln.startsWith("{")) return null;
    try {
      const obj = JSON.parse(ln);
      if (obj && typeof obj === "object" && !Array.isArray(obj)) events.push(obj);
    } catch {
      return null;
    }
  }
  if (events.length === 0) return null;
  const userMsgs = [];
  const errors = [];
  for (const ev of events) {
    const role = String(ev.role ?? ev.type ?? "").toLowerCase();
    let content = ev.content ?? ev.text ?? ev.message ?? "";
    if (Array.isArray(content)) {
      content = content.map((part) => part && typeof part === "object" ? String(part.text ?? "") : String(part)).join(" ");
    }
    const text = String(content).split(/\s+/).join(" ").trim();
    if (!text) continue;
    if (role === "user" || role === "human" || role === "input") {
      userMsgs.push(text);
    } else if (role.includes("error") || ev.is_error || text.toLowerCase().includes("fail")) {
      errors.push(text);
    }
  }
  if (userMsgs.length === 0 && errors.length === 0) return null;
  const inp = userMsgs.length > 0 ? userMsgs[userMsgs.length - 1].slice(0, 600) : "Reproduce failure from trace";
  const err = errors.length > 0 ? errors[errors.length - 1].slice(0, 400) : "Avoid the observed failure mode in the trace";
  return {
    input: inp,
    expected: `Handle the request cleanly without reproducing: ${err}`,
    rubric: "Succeeds on the user request without triggering the captured trace failure",
    reason: "Extracted from JSONL failure trace"
  };
}
function extractCaseHeuristic(raw) {
  const stripped = raw.trim();
  if (stripped.startsWith("{")) {
    try {
      const obj = JSON.parse(stripped);
      if (obj && typeof obj === "object" && !Array.isArray(obj) && (obj.input || obj.prompt)) {
        return {
          input: String(obj.input ?? obj.prompt).trim().slice(0, 1e3),
          expected: String(
            obj.expected ?? obj.expected_behavior ?? "Handle the request accurately without the observed error"
          ).trim().slice(0, 1e3),
          rubric: String(obj.rubric ?? "Matches expected behavior accurately and concisely").trim().slice(0, 500),
          reason: String(obj.reason ?? "Extracted from JSON trace").trim().slice(0, 300)
        };
      }
    } catch {
      const jsonl = extractFromJsonl(stripped);
      if (jsonl) return jsonl;
    }
  }
  const findField = (labels) => {
    const pat = new RegExp(`^(?:${labels.join("|")})\\s*[:\uFF1A]\\s*(.+)$`, "im");
    const m = pat.exec(stripped);
    return m ? m[1].trim() : "";
  };
  let inp = findField(["input", "prompt", "user", "request", "\uC785\uB825", "\uC694\uCCAD"]);
  let exp = findField(["expected", "want", "fix", "\uAE30\uB300", "\uAE30\uB300 \uACB0\uACFC"]);
  const err = findField(["error", "actual", "failure", "\uC624\uB958", "\uC2E4\uD328"]);
  const rubric = findField(["rubric", "\uAE30\uC900", "\uCC44\uC810 \uAE30\uC900"]);
  const reason = findField(["reason", "cause", "\uC6D0\uC778", "\uC774\uC720"]);
  if (!inp) {
    inp = stripped.split(/\r?\n/).map((l) => l.trim()).filter(Boolean).slice(0, 3).join(" ").slice(0, 600);
  }
  if (!exp) {
    exp = err ? `Avoid failure (${err.slice(0, 300)}) and fulfill the request accurately` : "Fulfill the request accurately without reproducing the trace issue";
  }
  return {
    input: inp,
    expected: exp,
    rubric: rubric || "Matches expected behavior accurately and concisely",
    reason: reason || (err ? `Failure trace: ${err.slice(0, 200)}` : "Extracted from failure trace")
  };
}
function parseTraceExtractorJson(raw) {
  let text = raw.trim();
  if (text.startsWith("```")) {
    text = text.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
  }
  let data;
  try {
    data = JSON.parse(text);
  } catch (err) {
    throw new TraceError(`Invalid extractor JSON: ${err?.message ?? err}`);
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    throw new TraceError("Extractor JSON must be an object");
  }
  const inp = String(data.input ?? "").trim();
  const exp = String(data.expected ?? "").trim();
  if (!inp || !exp) {
    throw new TraceError("Extractor JSON must include non-empty 'input' and 'expected'");
  }
  return {
    input: inp,
    expected: exp,
    rubric: String(data.rubric ?? "").trim() || "Matches expected behavior accurately and concisely",
    reason: String(data.reason ?? "").trim() || "Extracted via CLI from failure trace"
  };
}

// src/pipelines/review.ts
function collectArenaArtifactPaths(assetName, candidateId) {
  const latest = findLatestHoldoutReport(assetName);
  if (!latest) return [];
  const raw = loadJsonState(latest);
  const rows = Array.isArray(raw.details) ? raw.details : Array.isArray(raw.results) ? raw.results : [];
  const out = [];
  const seen = /* @__PURE__ */ new Set();
  for (const row of rows) {
    if (!row || String(row.candidate ?? "") !== candidateId) continue;
    const artifacts = row.artifacts;
    if (!artifacts || typeof artifacts !== "object") continue;
    for (const rec of Object.values(artifacts)) {
      const pStr = String(rec?.path ?? "").trim();
      if (!pStr) continue;
      const full = expandHome(pStr);
      if (isFile(full)) {
        const resolved = fs14.realpathSync(full);
        if (!seen.has(resolved) && !resolved.split(path14.sep).includes("evals") && path14.basename(resolved) !== "holdout.yaml") {
          seen.add(resolved);
          out.push(resolved);
        }
      }
    }
  }
  return out;
}
function cmdContract(args) {
  const asset = path14.join(paths.assetsDir, args.name);
  if (!isDir(asset)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const meta = parseYamlMapping(path14.join(asset, "meta.yaml"));
  if (args.init) {
    const reqPath = path14.join(asset, "requirements.json");
    if (fs14.existsSync(reqPath) && !args.force) {
      console.error(`Error: ${reqPath} already exists (use --force to overwrite)`);
      return 1;
    }
    const devPath = path14.join(asset, "evals", "dev.yaml");
    const devCases = isFile(devPath) ? parseEvalCasesYaml(devPath) : [];
    const draft = draftContract(asset, meta, devCases);
    fs14.writeFileSync(reqPath, JSON.stringify(draft, null, 2) + "\n", "utf-8");
    console.log(`Generated unapproved contract draft: ${reqPath}`);
    console.log(`  ${draft.requirements.length} requirement(s), ${draft.references.length} reference(s)`);
    console.log("  Next: review requirements.json and set approved=true with approved_by.");
    return 0;
  }
  const champion = resolveChampionPath(asset, meta);
  if (!champion) {
    console.error("Error: Champion not found");
    return 1;
  }
  let targetPaths = { champion, ...candidateEntries(asset) };
  if (args.candidate) {
    const wanted = args.candidate.replace(/\.md$/, "");
    if (!(wanted in targetPaths)) {
      console.error("Error: candidate not found");
      return 1;
    }
    targetPaths = { [wanted]: targetPaths[wanted] };
  }
  const checks = {};
  for (const [cid, p] of Object.entries(targetPaths)) {
    checks[cid] = checkContract(asset, p, champion);
  }
  if (args.output) {
    const outPath = expandHome(args.output);
    fs14.mkdirSync(path14.dirname(outPath), { recursive: true });
    fs14.writeFileSync(outPath, JSON.stringify({ asset: args.name, contract_checks: checks }, null, 2) + "\n", "utf-8");
  }
  const displayGates = {};
  for (const [cid, c] of Object.entries(checks)) displayGates[cid] = { ...c, eligible: false };
  console.log(gatesMarkdown(displayGates));
  return Object.values(checks).every((c) => c.status === "PASS") ? 0 : 2;
}
async function cmdVerify(args) {
  const asset = path14.join(paths.assetsDir, args.name);
  if (!isDir(asset)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const meta = parseYamlMapping(path14.join(asset, "meta.yaml"));
  const champion = resolveChampionPath(asset, meta);
  if (!champion) {
    console.error("Error: Champion not found");
    return 1;
  }
  const candId = args.candidate.replace(/\.md$/, "");
  let candPath = null;
  if (candId === "champion") {
    candPath = champion;
  } else {
    const pkg = path14.join(asset, "candidates", candId, "SKILL.md");
    const flat = path14.join(asset, "candidates", `${candId}.md`);
    candPath = isFile(pkg) ? pkg : isFile(flat) ? flat : null;
  }
  if (!candPath) {
    console.error(`Error: candidate '${args.candidate}' not found`);
    return 1;
  }
  let contract;
  let contractText;
  try {
    [contract, contractText] = loadContract(asset);
  } catch (err) {
    console.error(`Error: ${err?.message ?? err}`);
    return 2;
  }
  const sources = (args.evidence ?? []).map((p) => expandHome(p));
  if (args.fromArena || sources.length === 0) {
    for (const p of collectArenaArtifactPaths(args.name, candId)) {
      if (!sources.includes(p)) sources.push(p);
    }
  }
  const verificationPath = path14.join(asset, "verification", `${candId}.json`);
  console.log(`Independent contract verification (verify): ${args.name} / ${candId}`);
  console.log(`  Candidate  : ${candPath}`);
  console.log(`  Evidence   : ${sources.length} file(s)`);
  console.log(`  Output     : ${verificationPath}`);
  if (args.dryRun) {
    console.log(`  Mode       : ${args.cli ? `independent (${args.cli})` : "scaffold (UNVERIFIED)"}`);
    console.log("\n[dry-run] Verification plan checked; no files written.");
    return 0;
  }
  let evidenceMap;
  try {
    evidenceMap = stageEvidenceFiles(asset, candId, sources);
  } catch (err) {
    console.error(`Error: ${err?.message ?? err}`);
    return 2;
  }
  let reqResults;
  let reviewedBy = (args.reviewer ?? "").trim();
  if (args.cli || args.backend === "api") {
    if (Object.keys(evidenceMap).length === 0) {
      console.error("Error: independent verification requires at least 1 evidence file (--evidence or --from-arena).");
      return 2;
    }
    const cfg = parseYamlMapping(paths.configPath);
    const model = (args.model || String(cfg.default_model ?? "")).trim();
    const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
    const snippets = [];
    for (const [rel, digest] of Object.entries(evidenceMap)) {
      const full = path14.resolve(asset, rel);
      const size = fs14.statSync(full).size;
      const body = fs14.readFileSync(full, "utf-8").slice(0, 4e3);
      snippets.push(`### Evidence: ${rel} (sha256=${digest.slice(0, 12)}..., ${size} bytes)
${body}`);
    }
    const reqIds = contract.requirements.map((r) => String(r.id));
    const prompt = `You are an independent contract verifier for skill-walker.
Inspect the candidate and staged evidence files against every requirement.
Respond with RAW JSON ONLY: {"requirements": {"<id>": {"status": "PASS|FAIL|UNVERIFIED", "reason": "..."}}}
Required IDs: ${JSON.stringify(reqIds)}

## Contract & References
${contractText}

## Candidate
${fs14.readFileSync(candPath, "utf-8").slice(0, 8e3)}

## Staged Evidence Files
${snippets.join("\n\n")}
`;
    const { result, resolved } = await runModelPrompt(cfg, {
      backend: args.backend,
      cli: args.cli,
      prompt,
      timeoutSec: 180,
      isolated: true,
      model,
      effort,
      allowTools: false
    });
    try {
      reqResults = parseReviewerJson(result.text, reqIds);
    } catch (err) {
      console.error(`Error: failed to parse reviewer response: ${err?.message ?? err}`);
      return 2;
    }
    reviewedBy = reviewedBy || `independent-${resolved.mode}:${resolved.cli ?? resolved.apiProvider?.provider ?? "api"}:${model || "default"}`;
  } else {
    reviewedBy = reviewedBy || "scaffold:pending-human-review";
  }
  let record;
  try {
    record = buildVerificationRecord(asset, candPath, champion, reviewedBy, evidenceMap, reqResults);
  } catch (err) {
    console.error(`Error: ${err?.message ?? err}`);
    return 2;
  }
  fs14.mkdirSync(path14.dirname(verificationPath), { recursive: true });
  fs14.writeFileSync(verificationPath, JSON.stringify(record, null, 2) + "\n", "utf-8");
  console.log(`Saved verification record: ${verificationPath}`);
  const check = checkContract(asset, candPath, champion);
  console.log(gatesMarkdown({ [candId]: { ...check, eligible: false } }));
  args.onRefresh?.();
  return check.status === "PASS" ? 0 : 2;
}
async function cmdCapture(args) {
  const assetDir = path14.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  let inp = (args.input ?? "").trim();
  let expected = (args.expected ?? "").trim();
  let rubric = (args.rubric ?? "").trim();
  let reason = (args.reason ?? "").trim();
  if (args.fromTrace?.trim()) {
    let traceText;
    try {
      traceText = loadTraceText(args.fromTrace.trim());
    } catch (err) {
      console.error(`Error: ${err?.message ?? err}`);
      return 1;
    }
    if (args.cli) {
      const cfg = parseYamlMapping(paths.configPath);
      const prompt = `Extract a single reusable dev evaluation case from the following failure trace.
Respond with RAW JSON ONLY: {"input": "...", "expected": "...", "rubric": "...", "reason": "..."}

## Trace
${traceText}
`;
      const { result } = await runModelPrompt(cfg, {
        backend: args.backend,
        cli: args.cli,
        prompt,
        timeoutSec: 120,
        isolated: true,
        model: (args.model || String(cfg.default_model ?? "")).trim(),
        allowTools: false
      });
      try {
        const extracted = parseTraceExtractorJson(result.text);
        inp = inp || extracted.input;
        expected = expected || extracted.expected;
        rubric = rubric || extracted.rubric;
        reason = reason || extracted.reason;
      } catch (err) {
        console.error(`Error: ${err instanceof TraceError ? err.message : err}`);
        return 1;
      }
    } else {
      const extracted = extractCaseHeuristic(traceText);
      inp = inp || extracted.input;
      expected = expected || extracted.expected;
      rubric = rubric || extracted.rubric;
      reason = reason || extracted.reason;
    }
  }
  if (!inp || !expected) {
    console.error("Error: provide --input and --expected, or use --from-trace <file>.");
    return 1;
  }
  const split = args.split || "dev";
  const evalPath = path14.join(assetDir, "evals", `${split}.yaml`);
  fs14.mkdirSync(path14.dirname(evalPath), { recursive: true });
  const existing = parseEvalCasesYaml(evalPath);
  let maxNum = 0;
  for (const c of existing) {
    const m = /(\d+)$/.exec(String(c.id ?? ""));
    if (m) maxNum = Math.max(maxNum, Number(m[1]));
  }
  const caseId = maxNum > 0 ? `${split}-${String(maxNum + 1).padStart(3, "0")}` : `${split}-${Date.now()}`;
  reason = reason || `Captured via CLI on ${(/* @__PURE__ */ new Date()).toISOString().slice(0, 10)}`;
  rubric = rubric || "Matches expected behavior accurately and concisely";
  const entry = [
    "",
    `- id: ${caseId}`,
    `  input: ${yamlQuote(inp)}`,
    `  expected: ${yamlQuote(expected)}`,
    `  rubric: ${yamlQuote(rubric)}`,
    `  captured_reason: ${yamlQuote(reason)}`,
    ""
  ].join("\n");
  if (args.dryRun) {
    console.log(`[dry-run] Case preview for ${evalPath}:${entry}`);
    return 0;
  }
  fs14.appendFileSync(evalPath, entry, "utf-8");
  console.log(`Added case ${caseId}: ${evalPath}`);
  return 0;
}
function cmdJob(args) {
  if (args.action === "list") {
    const jobs = listHostJobs();
    if (jobs.length === 0) {
      console.log(`No host-delegation jobs (${paths.jobsDir}).`);
      return 0;
    }
    printTable(
      ["Job ID", "Kind", "Asset", "Split", "Host", "Progress", "Status"],
      jobs.map((j) => {
        const done = j.items.filter((i) => i.status !== "pending").length;
        return [j.job_id, j.kind, j.asset || "-", j.split || "-", j.host_agent, `${done}/${j.items.length}`, j.status];
      })
    );
    return 0;
  }
  if (args.action === "submit") {
    if (!args.jobId || !args.item) {
      console.error("Error: job submit requires <job_id> and --item <item_id>");
      return 1;
    }
    const text = args.outputFile ? fs14.readFileSync(expandHome(args.outputFile), "utf-8") : args.output ?? "";
    const passVal = args.pass === "true" ? true : args.pass === "false" ? false : void 0;
    const updated = submitHostJobItem(args.jobId, args.item, text, {
      score: typeof args.score === "number" && Number.isFinite(args.score) ? args.score : void 0,
      pass: passVal,
      reason: args.reason || void 0
    });
    const done = updated.items.filter((i) => i.status !== "pending").length;
    console.log(`Submitted ${args.item} (${done}/${updated.items.length}, status=${updated.status})`);
    return 0;
  }
  if (args.action === "submit-batch") {
    if (!args.jobId) {
      console.error("Error: job submit-batch requires <job_id> and --file <path> or --json <payload>");
      return 1;
    }
    let raw = "";
    if (args.file) {
      raw = fs14.readFileSync(expandHome(args.file), "utf-8");
    } else if (args.jsonInput) {
      raw = args.jsonInput;
    } else {
      console.error("Error: provide --file <results.json> or --json '<array>'");
      return 1;
    }
    let parsed;
    try {
      parsed = JSON.parse(raw);
    } catch (err) {
      console.error(`Error: invalid JSON payload: ${err?.message ?? err}`);
      return 1;
    }
    const entries = Array.isArray(parsed) ? parsed : Array.isArray(parsed?.items) ? parsed.items : [];
    if (entries.length === 0) {
      console.error("Error: batch payload must be a non-empty JSON array (or { items: [...] })");
      return 1;
    }
    const updated = submitHostJobBatch(args.jobId, entries);
    const done = updated.items.filter((i) => i.status !== "pending").length;
    console.log(`Submitted ${entries.length} item(s) in batch (${done}/${updated.items.length}, status=${updated.status})`);
    if (args.finalize && updated.status === "completed") {
      return cmdJob({ action: "finalize", jobId: args.jobId, onRefresh: args.onRefresh });
    }
    return 0;
  }
  if (args.action === "show" || args.action === "finalize") {
    if (!args.jobId) {
      console.error(`Error: job ${args.action} requires <job_id>`);
      return 1;
    }
    const job = loadHostJob(args.jobId);
    if (!job) {
      console.error(`Error: job '${args.jobId}' not found`);
      return 1;
    }
    if (args.action === "show") {
      console.log(JSON.stringify(job, null, 2));
      return 0;
    }
    const pending = job.items.filter((i) => i.status === "pending");
    if (pending.length > 0) {
      console.error(`Error: ${pending.length} item(s) still pending in job ${job.job_id}`);
      return 2;
    }
    if (job.kind === "evolve") {
      const assetDir2 = path14.join(paths.assetsDir, job.asset);
      const candDir = path14.join(assetDir2, "candidates");
      fs14.mkdirSync(candDir, { recursive: true });
      for (const item of job.items) {
        let raw = String(item.output ?? "").trim();
        if (raw.startsWith("```")) raw = raw.replace(/^```[a-zA-Z0-9_-]*\s*|\s*```$/g, "").trim();
        const targetDir = path14.join(candDir, item.candidate);
        if (fs14.existsSync(targetDir)) fs14.rmSync(targetDir, { recursive: true, force: true });
        try {
          const written = writeGeneratedBundle(raw, targetDir);
          console.log(`  Wrote bundle: ${written}`);
        } catch {
          const mdOut = path14.join(candDir, `${item.candidate}.md`);
          fs14.writeFileSync(mdOut, raw + "\n", "utf-8");
          console.log(`  Wrote candidate markdown: ${mdOut}`);
        }
      }
      console.log(`Finalized host evolve job ${job.job_id} (${job.items.length} candidate(s)).`);
      return 0;
    }
    if (job.kind === "critic" || job.kind === "radar") {
      const text = job.items.map((i) => String(i.output ?? "")).join("\n\n");
      const today = (/* @__PURE__ */ new Date()).toISOString().slice(0, 10);
      const outPath = job.kind === "critic" ? path14.join(paths.reportsDir, `${job.asset}-critic-${today}.md`) : path14.join(paths.radarPatternsDir, `${today}.md`);
      fs14.mkdirSync(path14.dirname(outPath), { recursive: true });
      fs14.writeFileSync(outPath, text + "\n", "utf-8");
      console.log(`Finalized host ${job.kind} job ${job.job_id}: ${outPath}`);
      return 0;
    }
    const assetDir = path14.join(paths.assetsDir, job.asset);
    if (isDir(assetDir)) {
      const meta = parseYamlMapping(path14.join(assetDir, "meta.yaml"));
      const championPath = resolveChampionPath(assetDir, meta);
      const suitePath = path14.join(assetDir, "evals", `${job.split}.yaml`);
      const budget = Budget.fromMeta(meta);
      const allCands = {
        champion: championPath,
        bare: null,
        ...candidateEntries(assetDir)
      };
      const candidateMeta = {};
      const bundles = {};
      for (const [cid, cPath] of Object.entries(allCands)) {
        if (cPath && isFile(cPath)) {
          candidateMeta[cid] = { chars: fs14.readFileSync(cPath, "utf-8").length, budgetLimits: budget.toLimits() };
          bundles[cid] = bundleHashes(cPath);
        } else {
          candidateMeta[cid] = { chars: 0, budgetLimits: budget.toLimits() };
        }
      }
      const details = job.items.map((item) => {
        const score = typeof item.score === "number" ? item.score : 100;
        const pass = typeof item.pass === "boolean" ? item.pass : !item.error && score >= 70;
        const usage = item.usage ?? {};
        return {
          candidate: item.candidate,
          case_id: item.case_id,
          score,
          pass: !item.error && pass,
          reason: item.reason ?? (item.error || "Evaluated via host-agent delegation"),
          error: item.error,
          output: item.output ?? "",
          latency_sec: item.elapsed_sec ?? 1,
          cost_usd: 0,
          usage,
          artifacts: {},
          budget_check: budget.check(usage, item.elapsed_sec ?? 1, item.output ?? "")
        };
      });
      const summaries = summarizeArenaResults(details, candidateMeta);
      const byId = new Map(summaries.map((s) => [s.id, s]));
      const champSum = byId.get("champion") ?? null;
      const bareSum = byId.get("bare") ?? null;
      const bv = bareVerdict(champSum?.avg_score, bareSum?.avg_score);
      const promotionGates = {};
      if (championPath) {
        for (const [cid, cPath] of Object.entries(allCands)) {
          if (!cid.startsWith("challenger_") || !cPath) continue;
          const cCheck = checkContract(assetDir, cPath, championPath);
          promotionGates[cid] = promotionGate(cCheck, byId.get(cid) ?? null, champSum, job.split);
        }
      }
      const runId = historyId();
      const report = {
        run_id: runId,
        generated_at: (/* @__PURE__ */ new Date()).toISOString(),
        asset: job.asset,
        split: job.split,
        engine: "host",
        cli: "host",
        model: job.host_agent,
        effort: "",
        verdict: bv.badge,
        bare_delta: bv.delta,
        promotion: Object.entries(promotionGates).filter(([, g]) => g.eligible).map(([id]) => id).join(", ") || "Keep Champion",
        summaries,
        details,
        promotion_gates: promotionGates,
        run_meta: { error_count: details.filter((d) => Boolean(d.error)).length, backend: "host", job_id: job.job_id },
        evaluation: {
          promotion_inputs: isFile(suitePath) ? promotionInputs(assetDir, suitePath) : {},
          inputs_changed: false,
          bundles
        }
      };
      fs14.mkdirSync(paths.reportsDir, { recursive: true });
      const resultPath = path14.join(paths.reportsDir, `${job.asset}-${job.split}-host-result.json`);
      writeJsonAtomically(resultPath, report);
      writeHistory("arena", runId, dashboardReport(report));
      args.onRefresh?.();
      console.log(`Finalized host job ${job.job_id} (${job.items.length} completed item(s)) -> ${resultPath}`);
      console.log(`Verdict: ${bv.badge}`);
      return 0;
    }
    console.log(`Finalized host job ${job.job_id} (${job.items.length} completed item(s)).`);
    return 0;
  }
  console.error(`Error: unknown job action '${args.action}' (expected: list, show, submit, submit-batch, finalize)`);
  return 1;
}

// src/pipelines/workflows.ts
import crypto9 from "node:crypto";
import fs16 from "node:fs";
import path16 from "node:path";

// src/reports/briefing.ts
import { spawnSync } from "node:child_process";
import fs15 from "node:fs";
import path15 from "node:path";
function buildImprovementReport(name, report, candidateId) {
  const summaries = report.summaries ?? [];
  const champ = summaries.find((s) => s.id === "champion");
  const bare = summaries.find((s) => s.id === "bare");
  const cand = summaries.find((s) => s.id === candidateId);
  if (!champ || !cand) return "";
  const scoreDelta = Number(cand.avg_score ?? 0) - Number(champ.avg_score ?? 0);
  const charsDeltaPct = champ.prompt_chars > 0 ? (cand.prompt_chars - champ.prompt_chars) / champ.prompt_chars * 100 : 0;
  const bv = bareVerdict(cand.avg_score, bare?.avg_score);
  const lines = [
    `# Improvement Summary: ${name} (${candidateId})`,
    "",
    `- **Takeaway**: Champion ${Number(champ.avg_score).toFixed(1)} -> ${candidateId} ${Number(cand.avg_score).toFixed(1)} (${scoreDelta >= 0 ? "+" : ""}${scoreDelta.toFixed(1)}) \xB7 \uAE38\uC774 ${charsDeltaPct >= 0 ? "+" : ""}${charsDeltaPct.toFixed(1)}% \xB7 **${bv.badge}**`,
    `- **Efficiency**: chars ${champ.prompt_chars} -> ${cand.prompt_chars}, latency ${Number(champ.avg_latency).toFixed(1)}s -> ${Number(cand.avg_latency).toFixed(1)}s`,
    "",
    "| Case | Champion | Candidate | Note |",
    "| --- | ---: | ---: | --- |"
  ];
  const details = report.details ?? [];
  const champCases = /* @__PURE__ */ new Map();
  const candCases = /* @__PURE__ */ new Map();
  for (const row of details) {
    if (row.candidate === "champion") champCases.set(String(row.case_id), row);
    if (row.candidate === candidateId) candCases.set(String(row.case_id), row);
  }
  for (const [cid, crow] of candCases.entries()) {
    const ch = champCases.get(cid);
    const before = ch ? `${Number(ch.score).toFixed(0)} (${ch.pass ? "PASS" : "FAIL"})` : "-";
    const after = `${Number(crow.score).toFixed(0)} (${crow.pass ? "PASS" : "FAIL"})`;
    lines.push(`| ${cid} | ${before} | ${after} | ${String(crow.reason ?? "").replace(/\|/g, "\\|")} |`);
  }
  const gate = (report.promotion_gates ?? {})[candidateId];
  if (gate) {
    lines.push("", `## Contract & Gate Status: \`${gate.status}\``);
    for (const r of gate.reasons ?? []) lines.push(`- ${r}`);
  }
  return lines.join("\n") + "\n";
}
function cmdImprove(args) {
  const split = args.split || "holdout";
  const prefix = `${args.name}-${split}-`;
  if (!isDir(paths.reportsDir)) {
    console.error(`Error: reports directory not found (${paths.reportsDir})`);
    return 1;
  }
  const matches = fs15.readdirSync(paths.reportsDir).filter((f) => f.startsWith(prefix) && f.endsWith("-result.json") && (!args.cli || f.includes(`-${args.cli}-`))).map((f) => path15.join(paths.reportsDir, f)).sort((a, b) => fs15.statSync(b).mtimeMs - fs15.statSync(a).mtimeMs);
  if (matches.length === 0) {
    console.error(`Error: no Arena result found for '${args.name}' (${split})`);
    return 1;
  }
  const rep = loadJsonState(matches[0]);
  const challengers = (rep.summaries ?? []).filter((s) => String(s.id ?? "").startsWith("challenger_"));
  const candId = args.candidate || String(challengers[0]?.id ?? "");
  if (!candId) {
    console.error("Error: no challenger candidate found in Arena report.");
    return 1;
  }
  const md = buildImprovementReport(args.name, rep, candId);
  const outPath = path15.join(paths.reportsDir, `${args.name}-improvement.md`);
  fs15.writeFileSync(outPath, md, "utf-8");
  console.log(md);
  console.log(`Saved: ${outPath}`);
  return 0;
}
function generateBriefingMarkdown() {
  const cfg = isFile(paths.configPath) ? parseYamlMapping(paths.configPath) : {};
  const searchDirs = discoverDirsFromConfig(cfg);
  const portfolio = analyzePortfolio(searchDirs, registeredAssetMetas());
  const activeNames = (portfolio.skills ?? []).filter((s) => s.status === "registered" || s.status === "unregistered").map((s) => String(s.name));
  portfolio.usage = scanSkillUsage(activeNames, { days: Number(cfg.usage_days ?? DEFAULT_USAGE_DAYS) || DEFAULT_USAGE_DAYS });
  const bareDeltas = loadBareDeltasForRegistered();
  const sleep = classifyPortfolioSleep(portfolio, bareDeltas);
  const lines = [
    "# skill-walker Briefing",
    "",
    `> **don't sleep. use skill-walker.** \u2014 *Keep your evals. Delete your prompts.*`,
    `> Updated: ${(/* @__PURE__ */ new Date()).toISOString().slice(0, 19).replace("T", " ")} UTC`,
    "",
    "## Savings & Health Summary (Awake vs Asleep)",
    "",
    `- **\uD55C\uB208\uC5D0 \uBCF4\uAE30**: ${sleep.headline}`,
    `- **\uC0C1\uD0DC \uC694\uC57D**: \u{1F7E2} \uC798 \uC4F0\uB294 \uC911 ${sleep.counts.awake}\uAC1C (${sleep.awake_pct}%) \xB7 \u{1F7E1} \uB108\uBB34 \uAE40 ${sleep.counts.heavy}\uAC1C \xB7 \u{1F634} \uC548 \uC500/\uD6A8\uACFC \uC5C6\uC74C ${sleep.counts.asleep}\uAC1C \xB7 \u{1F525} \uACB9\uCE68/\uC911\uBCF5 ${sleep.counts.friction}\uAC1C`,
    `- **AI\uAC00 \uB9E4\uBC88 \uC77D\uB294 \uBD84\uB7C9**: ~${Number(portfolio.summary?.total_desc_tokens ?? 0).toLocaleString()} \uD1A0\uD070 (\uC815\uB9AC \uC2DC -${sleep.reclaimable_pct}% \uAC00\uBCBC\uC6CC\uC9D0)`,
    "",
    "## Action Items",
    ""
  ];
  if (sleep.priorities.length === 0) {
    lines.push("\uBAA8\uB4E0 \uC2A4\uD0AC\uC774 \uAE54\uB054\uD558\uAC8C \uC798 \uC4F0\uC774\uACE0 \uC788\uC5B4\uC694. \uC9C0\uAE08 \uC815\uB9AC\uD560 \uD56D\uBAA9\uC774 \uC5C6\uC2B5\uB2C8\uB2E4.");
  } else {
    lines.push("| # | \uC2A4\uD0AC | \uC0C1\uD0DC | \uC774\uC720 | \uCD94\uCC9C \uD589\uB3D9 |");
    lines.push("| ---: | --- | --- | --- | --- |");
    sleep.priorities.forEach((item, idx) => {
      lines.push(
        `| ${idx + 1} | \`${item.name}\` | ${item.state} | ${item.reasons.join(" \xB7 ").replace(/\|/g, "\\|")} | ${item.action} |`
      );
    });
  }
  lines.push("", "## Registered Assets (Does it beat Bare?)", "");
  const assets = iterAssets();
  if (assets.length === 0) {
    lines.push(`\uB4F1\uB85D\uB41C \uC2A4\uD0AC\uC774 \uC5C6\uC2B5\uB2C8\uB2E4. \`${WALKER_CMD} discover --register\`\uB85C \uCD94\uAC00\uD558\uC138\uC694.`);
  } else {
    lines.push("| \uC2A4\uD0AC | \uC885\uB958 | \uC2A4\uD0AC \uC5C6\uC74C \uB300\uBE44 \uD6A8\uACFC | \uCD5C\uADFC \uB9AC\uD3EC\uD2B8 |");
    lines.push("| --- | --- | --- | --- |");
    fs15.mkdirSync(path15.join(paths.reportsDir, "assets"), { recursive: true });
    for (const assetDir of assets) {
      const name = path15.basename(assetDir);
      const meta = parseYamlMapping(path15.join(assetDir, "meta.yaml"));
      const latest = findLatestHoldoutReport(name);
      const rep = latest ? loadJsonState(latest) : null;
      const champ = rep?.summaries?.find((s) => s.id === "champion");
      const bare = rep?.summaries?.find((s) => s.id === "bare");
      const bv = bareVerdict(champ?.avg_score, bare?.avg_score);
      const assetRel = `assets/${name}.md`;
      lines.push(`| [${name}](${assetRel}) | ${meta.kind ?? "skill"} | ${bv.badge} | ${latest ? path15.basename(latest) : "-"} |`);
      const assetMd = [
        `# Asset Report: ${name}`,
        "",
        `- Kind: \`${meta.kind ?? "skill"}\``,
        `- Source: \`${meta.source_path ?? "-"}\``,
        `- **Bare Verdict**: ${bv.badge}`,
        "",
        rep ? `## Latest Holdout Arena (${rep.generated_at ?? ""})

| Candidate | Avg Score | Passed | Chars |
| --- | ---: | ---: | ---: |
` + (rep.summaries ?? []).map((s) => `| ${s.id} | ${Number(s.avg_score).toFixed(1)} | ${s.passed}/${s.total} | ${s.prompt_chars} |`).join("\n") : "_No holdout Arena report yet._",
        ""
      ].join("\n");
      fs15.writeFileSync(path15.join(paths.reportsDir, assetRel), assetMd, "utf-8");
    }
  }
  fs15.mkdirSync(paths.reportsDir, { recursive: true });
  const briefingPath = path15.join(paths.reportsDir, "BRIEFING.md");
  const content = lines.join("\n") + "\n";
  fs15.writeFileSync(briefingPath, content, "utf-8");
  return { briefingPath, content };
}
function cmdView(args) {
  const { briefingPath, content } = generateBriefingMarkdown();
  let targetPath = briefingPath;
  let outContent = content;
  if (args.name) {
    const assetPath = path15.join(paths.reportsDir, "assets", `${args.name}.md`);
    if (!isFile(assetPath)) {
      console.error(`Error: report not found for '${args.name}'`);
      return 1;
    }
    targetPath = assetPath;
    outContent = fs15.readFileSync(assetPath, "utf-8");
  }
  if (args.output) {
    fs15.mkdirSync(path15.dirname(args.output), { recursive: true });
    fs15.writeFileSync(args.output, outContent, "utf-8");
    targetPath = args.output;
  }
  if (args.printMd) {
    console.log(outContent);
  } else {
    console.log(`Generated briefing: ${targetPath}`);
  }
  if (args.open) {
    const opener = process.platform === "darwin" ? "open" : process.platform === "win32" ? "start" : "xdg-open";
    spawnSync(opener, [targetPath], { stdio: "ignore" });
  }
  return 0;
}

// src/pipelines/workflows.ts
var PLACEHOLDER_MARK = "Replace with";
function findLiveSkillFile(name) {
  for (const base of DEFAULT_DISCOVER_DIRS) {
    const cand = path16.join(expandHome(base), name, "SKILL.md");
    if (isFile(cand)) return cand;
  }
  return null;
}
function prepAsset(assetDir) {
  const notes = [];
  const metaPath = path16.join(assetDir, "meta.yaml");
  const meta = isFile(metaPath) ? parseYamlMapping(metaPath) : {};
  const entry = path16.join(assetDir, String(meta.entry_file ?? "SKILL.md"));
  const live = findLiveSkillFile(String(meta.name ?? path16.basename(assetDir)));
  if (isFile(entry) && fs16.statSync(entry).size < 400 && live && fs16.statSync(live).size > fs16.statSync(entry).size) {
    fs16.writeFileSync(entry, fs16.readFileSync(live, "utf-8"), "utf-8");
    notes.push(`synced stub asset body from live skill file (${live})`);
  }
  for (const split of ["dev", "holdout"]) {
    const evalPath = path16.join(assetDir, "evals", `${split}.yaml`);
    if (!isFile(evalPath)) continue;
    const raw = fs16.readFileSync(evalPath, "utf-8");
    const lines = raw.split(/(?<=\n)/);
    const header = [];
    const blocks = [];
    for (const ln of lines) {
      if (ln.startsWith("- id:")) blocks.push([ln]);
      else if (blocks.length > 0) blocks[blocks.length - 1].push(ln);
      else header.push(ln);
    }
    const blockTexts = blocks.map((b) => b.join(""));
    const real = blockTexts.filter((b) => !b.includes(PLACEHOLDER_MARK));
    if (real.length > 0 && real.length < blockTexts.length) {
      fs16.writeFileSync(evalPath, header.join("") + real.join(""), "utf-8");
      notes.push(`${split}: removed ${blockTexts.length - real.length} placeholder case(s) (${real.length} real kept)`);
    }
  }
  const reqPath = path16.join(assetDir, "requirements.json");
  if (isFile(reqPath)) {
    try {
      if (!JSON.parse(fs16.readFileSync(reqPath, "utf-8")).approved) {
        notes.push("behavior contract unapproved: review and approve draft");
      }
    } catch {
    }
  }
  return notes;
}
function cmdPrep(args) {
  const assetDir = path16.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const notes = prepAsset(assetDir);
  console.log(`Pre-eval prep: ${args.name}`);
  for (const n of notes.length > 0 ? notes : ["Nothing to clean up"]) console.log(`  - ${n}`);
  return 0;
}
async function cmdAuto(args) {
  const assetDir = path16.join(paths.assetsDir, args.name);
  if (!isDir(assetDir)) {
    console.error(`Error: asset '${args.name}' not found (${paths.assetsDir})`);
    return 1;
  }
  const metaPath = path16.join(assetDir, "meta.yaml");
  if (!isFile(metaPath)) {
    console.error(`Error: missing ${metaPath}`);
    return 1;
  }
  const meta = parseYamlMapping(metaPath);
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
  const mode = resolveGateMode(meta, args.mode ?? "", "fast");
  const tracks = args.tracks || "a,b";
  console.log(`Auto pipeline: ${args.name} (mode=${mode}, tracks=${tracks}, backend=${resolved.mode}, cli=${cliName})`);
  if (args.dryRun) {
    console.log("\n[dry-run] Pipeline plan verified; no model calls made.");
    return 0;
  }
  for (const n of prepAsset(assetDir)) console.log(`  [prep] ${n}`);
  if (!args.skipEvolve) {
    const rc = await cmdEvolve({
      name: args.name,
      tracks,
      cli: args.cli,
      backend: args.backend,
      model,
      effort,
      archiveExisting: true
    });
    if (rc !== 0) return rc;
  }
  const repTag = resolved.mode === "host" ? "host" : cliName;
  const repPath = findLatestHoldoutReport(args.name) ?? path16.join(paths.reportsDir, `${args.name}-holdout-${repTag}-result.json`);
  let reused = false;
  if (args.skipEvolve && isFile(repPath)) {
    const existing = loadJsonState(repPath);
    const suite = path16.join(assetDir, "evals", "holdout.yaml");
    const champion2 = resolveChampionPath(assetDir, meta);
    const ev = existing.evaluation ?? {};
    if (existing.asset === args.name && existing.split === "holdout" && !existing.run_meta?.error_count && ev.promotion_inputs && !ev.inputs_changed && isFile(suite) && champion2 && JSON.stringify(ev.promotion_inputs) === JSON.stringify(promotionInputs(assetDir, suite))) {
      const cands = candidateEntries(assetDir);
      const expectedBundles = { champion: bundleHashes(champion2) };
      for (const [cid, p] of Object.entries(cands)) expectedBundles[cid] = bundleHashes(p);
      if (JSON.stringify(ev.bundles) === JSON.stringify(expectedBundles)) {
        reused = true;
        console.log("  Reusing latest holdout scores with current verification evidence.");
      }
    }
  }
  if (!reused) {
    const arenaRc = await cmdArena({
      name: args.name,
      split: "holdout",
      cli: args.cli,
      backend: args.backend,
      model,
      effort
    });
    if (arenaRc !== 0) return arenaRc;
  }
  const finalRepPath = findLatestHoldoutReport(args.name) ?? path16.join(paths.reportsDir, `${args.name}-holdout-${repTag}-result.json`);
  if (!isFile(finalRepPath)) return 0;
  const rep = loadJsonState(finalRepPath);
  const summaries = rep.summaries ?? [];
  const champRow = summaries.find((s) => s.id === "champion") ?? null;
  const challengers = summaries.filter((s) => String(s.id ?? "").startsWith("challenger_"));
  if (challengers.length === 0) {
    generateBriefingMarkdown();
    return 0;
  }
  const best = challengers.sort((a, b) => Number(b.avg_score) - Number(a.avg_score) || Number(a.prompt_chars) - Number(b.prompt_chars))[0];
  const bestId = String(best.id);
  if (!args.skipVerify && isFile(path16.join(assetDir, "requirements.json"))) {
    const gateOk = mode === "fast" ? evaluateFastGate(champRow, best)[0] : promotionGate({ status: "PASS", reasons: [] }, best, champRow, "holdout").eligible;
    if (gateOk) {
      const evidenceFiles = [];
      const devSuite = path16.join(assetDir, "evals", "dev.yaml");
      if (isFile(devSuite)) {
        const devRc = await cmdArena({
          name: args.name,
          split: "dev",
          candidates: bestId,
          cli: args.cli,
          backend: args.backend,
          model,
          effort
        });
        const devRepPath = path16.join(paths.reportsDir, `${args.name}-dev-${cliName}-result.json`);
        if (devRc === 0 && isFile(devRepPath)) {
          const devRep = loadJsonState(devRepPath);
          const evLines = [`# ${bestId} dev Arena output evidence
`];
          for (const r of devRep.details ?? []) {
            let out = String(r.output ?? "").trim();
            if (out.length > 450) out = `${out.slice(0, 450).trimEnd()}...`;
            evLines.push(`## ${r.case_id ?? ""} \u2014 ${r.score ?? ""} (pass=${r.pass ?? ""})
${out}
`);
          }
          const evPath = path16.join(assetDir, "evidence", bestId, "dev-arena-outputs.md");
          fs16.mkdirSync(path16.dirname(evPath), { recursive: true });
          fs16.writeFileSync(evPath, evLines.join("\n"), "utf-8");
          evidenceFiles.push(evPath);
        }
      }
      await cmdVerify({
        name: args.name,
        candidate: bestId,
        evidence: evidenceFiles,
        fromArena: evidenceFiles.length === 0,
        cli: resolved.mode === "cli" ? cliName : args.cli,
        backend: args.backend || resolved.mode,
        model,
        effort
      });
    }
  }
  const champion = resolveChampionPath(assetDir, meta);
  const candPath = candidateEntries(assetDir)[bestId];
  const [ok, reason] = champion && candPath ? promotionDecision(rep, assetDir, champion, candPath, bestId, mode) : [false, "Missing Champion or candidate"];
  const imp = buildImprovementReport(args.name, rep, bestId);
  if (imp) {
    fs16.writeFileSync(path16.join(paths.reportsDir, `${args.name}-improvement.md`), imp, "utf-8");
    console.log(`
${imp}`);
  }
  console.log(`Decision: ${reason}`);
  if (ok) console.log(`Apply cmd: ${WALKER_CMD} promote ${args.name} ${bestId} --mode ${mode} --apply`);
  generateBriefingMarkdown();
  return 0;
}
function contractFingerprint(assetDir) {
  const reqPath = path16.join(assetDir, "requirements.json");
  if (!isFile(reqPath)) return "";
  try {
    const [, ctx] = loadContract(assetDir);
    return crypto9.createHash("sha256").update(ctx, "utf-8").digest("hex");
  } catch (err) {
    const msg = err instanceof ContractError ? err.message : String(err);
    return crypto9.createHash("sha256").update(fs16.readFileSync(reqPath, "utf-8") + msg, "utf-8").digest("hex");
  }
}
async function cmdWalk(args) {
  const cfg = parseYamlMapping(paths.configPath);
  const resolved = resolveBackend(cfg, args.backend ?? "", args.cli ?? "");
  const cliName = resolved.cli ?? resolveDefaultCli(cfg, args.cli ?? "");
  const model = (args.model || String(cfg.default_model ?? "")).trim();
  const effort = (args.effort || String(cfg.default_effort ?? "")).trim();
  const staleDays = args.staleDays || Number(cfg.stale_days ?? 14) || 14;
  const holdoutStaleDays = Number(cfg.holdout_stale_days ?? 30) || 30;
  if (!args.noDiscover) {
    const portfolio = analyzePortfolio(discoverDirsFromConfig(cfg), registeredAssetMetas());
    const unreg = portfolio.unregistered ?? [];
    if (unreg.length > 0) {
      const added = registerDiscoveredSkills(unreg, Boolean(args.dryRun));
      if (added.length > 0) {
        console.log(`${args.dryRun ? "[dry-run] Would auto-register" : "Auto-registered"} (${added.length}): ${added.join(", ")}`);
      }
    }
  }
  const assets = iterAssets();
  if (assets.length === 0) {
    console.log(`No registered assets (${paths.assetsDir}).`);
    return 0;
  }
  const walkState = loadJsonState(paths.walkStatePath);
  const assetStates = { ...walkState.assets ?? {} };
  const [latestRadarPath] = latestRadarPattern();
  const latestRadarMtime = latestRadarPath && isFile(latestRadarPath) ? fs16.statSync(latestRadarPath).mtimeMs : 0;
  const plan = [];
  const rows = [];
  for (const assetDir of assets) {
    const name = path16.basename(assetDir);
    const meta = parseYamlMapping(path16.join(assetDir, "meta.yaml"));
    const prev = assetStates[name] ?? {};
    const champ = resolveChampionPath(assetDir, meta);
    const srcHash = fileSha256(champ);
    const devHash = fileSha256(path16.join(assetDir, "evals", "dev.yaml"));
    const reasons = [];
    if (args.all) reasons.push("forced");
    const lastVerified = String(meta.last_verified ?? "").trim();
    if (!lastVerified) {
      reasons.push("never_verified");
    } else {
      const ts = Date.parse(lastVerified);
      if (Number.isNaN(ts)) reasons.push("invalid_last_verified");
      else {
        const ageDays = Math.floor((Date.now() - ts) / 864e5);
        if (ageDays > staleDays) reasons.push(`stale (${ageDays}d > ${staleDays}d)`);
      }
    }
    if (prev.source_sha256 && srcHash !== prev.source_sha256) reasons.push("source_changed");
    if (contractFingerprint(assetDir) !== (prev.contract_sha256 ?? "")) reasons.push("requirements_changed");
    if (prev.dev_sha256 && devHash !== prev.dev_sha256) reasons.push("dev_changed");
    if (prev.last_walk_at && latestRadarMtime > Date.parse(prev.last_walk_at)) reasons.push("new_radar");
    const hh = holdoutHealth(assetDir, holdoutStaleDays);
    plan.push({ dir: assetDir, reasons, srcHash, devHash });
    rows.push([name, String(meta.kind ?? "unknown"), reasons.length > 0 ? "yes" : "-", hh.summary, reasons.join(", ") || "unchanged"]);
  }
  const dirty = plan.filter((p) => p.reasons.length > 0);
  console.log(`Walk: home=${paths.homeDir} (backend=${resolved.mode}, stale_days=${staleDays}, mode=${args.all ? "all" : "dirty-only"})`);
  printTable(["Asset", "Kind", "Walk", "holdout", "Reason"], rows);
  console.log(`
Queued: ${dirty.length} / ${plan.length}`);
  if (args.dryRun) {
    console.log("[dry-run] Walk plan verified; skipped execution.");
    return 0;
  }
  const runId = historyId();
  const nowIso = (/* @__PURE__ */ new Date()).toISOString();
  let failed = false;
  const radarPromise = !args.skipRadar ? cmdRadar({ cli: args.cli, backend: args.backend, model, effort }) : Promise.resolve(0);
  const walkConcurrency = resolved.mode === "host" ? 1 : Math.min(dirty.length, 2);
  let nextIdx = 0;
  const runWorker = async () => {
    while (nextIdx < dirty.length) {
      const item = dirty[nextIdx++];
      const name = path16.basename(item.dir);
      let itemFailed = false;
      if (!args.arenaOnly) {
        const rc = await cmdEvolve({ name, tracks: args.tracks || "a,b", cli: args.cli, backend: args.backend, model, effort, archiveExisting: true });
        if (rc !== 0) itemFailed = true;
      }
      const arenaRc = await cmdArena({ name, split: "holdout", cli: args.cli, backend: args.backend, model, effort });
      if (arenaRc !== 0) itemFailed = true;
      if (!itemFailed) {
        assetStates[name] = {
          source_sha256: item.srcHash,
          dev_sha256: item.devHash,
          contract_sha256: contractFingerprint(item.dir),
          last_walk_at: nowIso
        };
      } else {
        failed = true;
      }
    }
  };
  const [radarRc] = await Promise.all([
    radarPromise,
    ...Array.from({ length: Math.max(0, walkConcurrency) }, () => runWorker())
  ]);
  if (radarRc !== 0) failed = true;
  writeHistory("walk", runId, { run_id: runId, started_at: nowIso, status: failed ? "failed" : "succeeded", queued: dirty.length });
  saveJsonState(paths.walkStatePath, { ...walkState, assets: assetStates, last_walk_at: nowIso });
  generateBriefingMarkdown();
  return failed ? 1 : 0;
}

// src/cli.ts
var HELP = `skill-walker \u2014 don't sleep. use skill-walker.
Keep your evals. Delete your prompts.

Usage:
  skill-walker [--home <dir>] <command> [options]

Commands:
  discover    Scan local/project skills for Awake/Heavy/Asleep/Friction sleep diagnosis (--ci, --json, --project, --register)
  doctor      Check Node LTS, CLIs/.app bundles, host agent session, direct APIs, and logs (--json)
  setup       Initialize ~/.skill-walker data home (--force)
  view        Generate BRIEFING.md and per-asset reports (--print, --open, --output)
  list        List registered assets
  status      Summarize engine, data home, pattern cards, and reports
  init        Register a new asset from template (<name> --kind <skill|harness|rule|agent>)
  prep        Pre-eval cleanup: sync stub content & remove template placeholders (<name>)
  capture     Add an eval case manually or via --from-trace (<name>)
  contract    Inspect or scaffold requirements.json (<name> [--init] [--force])
  verify      Scaffold or run independent contract verification (<name> <candidate>)
  arena       Benchmark Champion vs Bare vs Challengers (<name> [--split holdout|dev] [--backend auto|cli|host|api])
  evolve      Generate Track A (diet) / Track B (scripts/ redesign) candidates (<name>)
  critic      Run Track C design critique (<name>)
  radar       Update latest harness simplification pattern card (--topic)
  improve     Generate case-by-case improvement summary (<name> [candidate])
  promote     Preview diff or apply candidate with backup (<name> <candidate> [--apply])
  auto        End-to-end evolve -> holdout Arena -> verify -> summary (<name>)
  walk        Auto-discover and walk stale/changed assets (--all, --dry-run)
  job         Manage host-agent delegation jobs (list | show <id> | submit | submit-batch <id> --file <json> [--finalize] | finalize <id>)
`;
function extractGlobalHome(argv) {
  let home = "";
  const rest = [];
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--home" && i + 1 < argv.length) {
      home = argv[++i];
    } else if (argv[i].startsWith("--home=")) {
      home = argv[i].slice("--home=".length);
    } else {
      rest.push(argv[i]);
    }
  }
  return { home, rest };
}
async function main(argv = process.argv.slice(2)) {
  const { home, rest } = extractGlobalHome(argv);
  if (rest.length === 0 || rest[0] === "-h" || rest[0] === "--help") {
    console.log(HELP);
    return 0;
  }
  configureHome(resolveHomeDir(home));
  const [command, ...cmdArgs] = rest;
  const parse = (options) => parseArgs({ args: cmdArgs, options, allowPositionals: true, strict: false });
  try {
    switch (command) {
      case "discover": {
        const { values } = parse({
          register: { type: "boolean" },
          path: { type: "string", multiple: true },
          project: { type: "boolean" },
          ci: { type: "boolean" },
          "fail-on-bloat": { type: "boolean" },
          "max-desc-tokens": { type: "string" },
          json: { type: "boolean" },
          "dry-run": { type: "boolean" }
        });
        return cmdDiscover({
          register: Boolean(values.register),
          paths: values.path ?? [],
          includeProject: Boolean(values.project),
          ci: Boolean(values.ci),
          failOnBloat: Boolean(values["fail-on-bloat"]),
          maxDescTokens: Number(values["max-desc-tokens"] ?? 0),
          jsonOut: Boolean(values.json),
          dryRun: Boolean(values["dry-run"]),
          onRefresh: () => generateBriefingMarkdown()
        });
      }
      case "doctor": {
        const { values } = parse({ json: { type: "boolean" } });
        return cmdDoctor({ jsonOut: Boolean(values.json) });
      }
      case "list":
        return cmdList();
      case "status":
        return cmdStatus();
      case "setup": {
        const { values } = parse({ force: { type: "boolean" } });
        return cmdSetup({ home, force: Boolean(values.force) });
      }
      case "init": {
        const { values, positionals } = parse({
          kind: { type: "string" },
          source: { type: "string" },
          description: { type: "string" }
        });
        if (!positionals[0] || !values.kind) {
          console.error("Usage: skill-walker init <name> --kind <skill|harness|rule|agent>");
          return 1;
        }
        return cmdInit({
          name: positionals[0],
          kind: String(values.kind),
          source: String(values.source ?? ""),
          description: String(values.description ?? "")
        });
      }
      case "view": {
        const { values, positionals } = parse({
          print: { type: "boolean" },
          open: { type: "boolean" },
          output: { type: "string" }
        });
        return cmdView({
          name: positionals[0] ?? "",
          printMd: Boolean(values.print),
          open: Boolean(values.open),
          output: String(values.output ?? "")
        });
      }
      case "prep": {
        const { positionals } = parse({});
        if (!positionals[0]) {
          console.error("Usage: skill-walker prep <name>");
          return 1;
        }
        return cmdPrep({ name: positionals[0] });
      }
      case "capture": {
        const { values, positionals } = parse({
          input: { type: "string" },
          expected: { type: "string" },
          "from-trace": { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          split: { type: "string" },
          rubric: { type: "string" },
          reason: { type: "string" },
          "dry-run": { type: "boolean" }
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker capture <name> --input ... --expected ...");
          return 1;
        }
        return await cmdCapture({
          name: positionals[0],
          input: String(values.input ?? ""),
          expected: String(values.expected ?? ""),
          fromTrace: String(values["from-trace"] ?? ""),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          split: String(values.split ?? "dev"),
          rubric: String(values.rubric ?? ""),
          reason: String(values.reason ?? ""),
          dryRun: Boolean(values["dry-run"])
        });
      }
      case "contract": {
        const { values, positionals } = parse({
          candidate: { type: "string" },
          output: { type: "string" },
          init: { type: "boolean" },
          force: { type: "boolean" }
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker contract <name> [--init] [--force]");
          return 1;
        }
        return cmdContract({
          name: positionals[0],
          candidate: String(values.candidate ?? ""),
          output: String(values.output ?? ""),
          init: Boolean(values.init),
          force: Boolean(values.force)
        });
      }
      case "verify": {
        const { values, positionals } = parse({
          evidence: { type: "string", multiple: true },
          "from-arena": { type: "boolean" },
          reviewer: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "dry-run": { type: "boolean" }
        });
        if (!positionals[0] || !positionals[1]) {
          console.error("Usage: skill-walker verify <name> <candidate>");
          return 1;
        }
        return await cmdVerify({
          name: positionals[0],
          candidate: positionals[1],
          evidence: values.evidence ?? [],
          fromArena: Boolean(values["from-arena"]),
          reviewer: String(values.reviewer ?? ""),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          dryRun: Boolean(values["dry-run"]),
          onRefresh: () => generateBriefingMarkdown()
        });
      }
      case "arena": {
        const { values, positionals } = parse({
          split: { type: "string" },
          engine: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          models: { type: "string" },
          candidates: { type: "string" },
          provider: { type: "string" },
          jobs: { type: "string", short: "j" },
          "no-cache": { type: "boolean" },
          "dry-run": { type: "boolean" }
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker arena <name> [--split holdout|dev]");
          return 1;
        }
        return await cmdArena({
          name: positionals[0],
          split: String(values.split ?? "holdout"),
          engine: String(values.engine ?? ""),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          models: String(values.models ?? ""),
          candidates: String(values.candidates ?? ""),
          provider: String(values.provider ?? ""),
          jobs: Number(values.jobs ?? 0),
          noCache: Boolean(values["no-cache"]),
          dryRun: Boolean(values["dry-run"])
        });
      }
      case "evolve": {
        const { values, positionals } = parse({
          tracks: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "run-arena": { type: "boolean" },
          "archive-existing": { type: "boolean" },
          "dry-run": { type: "boolean" }
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker evolve <name>");
          return 1;
        }
        return await cmdEvolve({
          name: positionals[0],
          tracks: String(values.tracks ?? "a,b"),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          runArena: Boolean(values["run-arena"]),
          archiveExisting: Boolean(values["archive-existing"]),
          dryRun: Boolean(values["dry-run"])
        });
      }
      case "critic": {
        const { values, positionals } = parse({
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "dry-run": { type: "boolean" }
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker critic <name>");
          return 1;
        }
        return await cmdCritic({
          name: positionals[0],
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          dryRun: Boolean(values["dry-run"])
        });
      }
      case "radar": {
        const { values } = parse({
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          topic: { type: "string" },
          "dry-run": { type: "boolean" }
        });
        return await cmdRadar({
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          topic: String(values.topic ?? ""),
          dryRun: Boolean(values["dry-run"])
        });
      }
      case "improve": {
        const { values, positionals } = parse({
          split: { type: "string" },
          cli: { type: "string" }
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker improve <name> [candidate]");
          return 1;
        }
        return cmdImprove({
          name: positionals[0],
          candidate: positionals[1] ?? "",
          split: String(values.split ?? "holdout"),
          cli: String(values.cli ?? "")
        });
      }
      case "promote": {
        const { values, positionals } = parse({
          mode: { type: "string" },
          apply: { type: "boolean" },
          "full-diff": { type: "boolean" }
        });
        if (!positionals[0] || !positionals[1]) {
          console.error("Usage: skill-walker promote <name> <candidate> [--apply]");
          return 1;
        }
        return cmdPromote({
          name: positionals[0],
          candidate: positionals[1],
          mode: String(values.mode ?? ""),
          apply: Boolean(values.apply),
          fullDiff: Boolean(values["full-diff"]),
          onRefresh: () => generateBriefingMarkdown()
        });
      }
      case "auto": {
        const { values, positionals } = parse({
          mode: { type: "string" },
          tracks: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "skip-evolve": { type: "boolean" },
          "skip-verify": { type: "boolean" },
          "dry-run": { type: "boolean" }
        });
        if (!positionals[0]) {
          console.error("Usage: skill-walker auto <name>");
          return 1;
        }
        return await cmdAuto({
          name: positionals[0],
          mode: String(values.mode ?? ""),
          tracks: String(values.tracks ?? "a,b"),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          skipEvolve: Boolean(values["skip-evolve"]),
          skipVerify: Boolean(values["skip-verify"]),
          dryRun: Boolean(values["dry-run"])
        });
      }
      case "walk": {
        const { values } = parse({
          all: { type: "boolean" },
          "no-discover": { type: "boolean" },
          "skip-radar": { type: "boolean" },
          "arena-only": { type: "boolean" },
          tracks: { type: "string" },
          cli: { type: "string" },
          backend: { type: "string" },
          model: { type: "string" },
          effort: { type: "string" },
          "stale-days": { type: "string" },
          "dry-run": { type: "boolean" }
        });
        return await cmdWalk({
          all: Boolean(values.all),
          noDiscover: Boolean(values["no-discover"]),
          skipRadar: Boolean(values["skip-radar"]),
          arenaOnly: Boolean(values["arena-only"]),
          tracks: String(values.tracks ?? "a,b"),
          cli: String(values.cli ?? ""),
          backend: String(values.backend ?? ""),
          model: String(values.model ?? ""),
          effort: String(values.effort ?? ""),
          staleDays: Number(values["stale-days"] ?? 0),
          dryRun: Boolean(values["dry-run"])
        });
      }
      case "job": {
        const { values, positionals } = parse({
          item: { type: "string" },
          output: { type: "string" },
          "output-file": { type: "string" },
          file: { type: "string" },
          json: { type: "string" },
          finalize: { type: "boolean" },
          score: { type: "string" },
          pass: { type: "string" },
          reason: { type: "string" }
        });
        return cmdJob({
          action: positionals[0] ?? "list",
          jobId: positionals[1] ?? "",
          item: String(values.item ?? ""),
          output: String(values.output ?? ""),
          outputFile: String(values["output-file"] ?? ""),
          file: String(values.file ?? ""),
          jsonInput: String(values.json ?? ""),
          finalize: Boolean(values.finalize),
          score: values.score !== void 0 ? Number(values.score) : void 0,
          pass: values.pass !== void 0 ? String(values.pass) : void 0,
          reason: String(values.reason ?? ""),
          onRefresh: () => generateBriefingMarkdown()
        });
      }
      default:
        console.error(`Unknown command: ${command}
`);
        console.log(HELP);
        return 1;
    }
  } catch (err) {
    console.error(`Error: ${err?.message ?? err}`);
    return 1;
  }
}
process.exitCode = await main();
export {
  main
};
