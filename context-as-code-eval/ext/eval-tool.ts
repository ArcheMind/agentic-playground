/**
 * Registers a single `eval` tool backed by a persistent Python kernel whose
 * namespace is preloaded with the trial state. Kernel path and state path come
 * from PI_EVAL_KERNEL / PI_EVAL_STATE.
 */

import { spawn, type ChildProcess } from "node:child_process";
import * as readline from "node:readline";
import { Type } from "@earendil-works/pi-ai";
import { defineTool, type ExtensionAPI } from "@earendil-works/pi-coding-agent";

let kernel: ChildProcess | null = null;
const pending = new Map<string, (resp: { ok: boolean; output: string }) => void>();
let seq = 0;

function refKernel(): void {
	kernel!.ref();
	(kernel!.stdin as any).ref?.();
	(kernel!.stdout as any).ref?.();
}

function unrefKernel(): void {
	kernel!.unref();
	(kernel!.stdin as any).unref?.();
	(kernel!.stdout as any).unref?.();
}

function ensureKernel(): void {
	if (kernel) return;
	const kernelPath = process.env.PI_EVAL_KERNEL;
	if (!kernelPath) {
		throw new Error("PI_EVAL_KERNEL not set");
	}
	const args = [kernelPath];
	if (process.env.PI_EVAL_STATE) args.push("--state", process.env.PI_EVAL_STATE);
	if (process.env.PI_EVAL_INIT) args.push("--init", process.env.PI_EVAL_INIT);
	kernel = spawn("python3", args, {
		stdio: ["pipe", "pipe", "inherit"],
	});
	// Unref while idle so the kernel never holds pi's event loop open after the
	// run ends; execute() re-refs for the duration of each pending request.
	unrefKernel();
	const rl = readline.createInterface({ input: kernel.stdout! });
	rl.on("line", (line) => {
		const resp = JSON.parse(line);
		pending.get(resp.id)?.(resp);
		pending.delete(resp.id);
	});
}

const evalTool = defineTool({
	name: "eval",
	label: "eval",
	description:
		"Evaluate Python code in the live session. The namespace persists across calls; " +
		"all previously defined variables remain available.",
	parameters: Type.Object({
		code: Type.String({ description: "Python code to evaluate" }),
	}),

	async execute(_toolCallId, params) {
		ensureKernel();
		refKernel();
		const id = String(++seq);
		try {
			const resp = await new Promise<{ ok: boolean; output: string }>((resolve) => {
				pending.set(id, resolve);
				kernel!.stdin!.write(JSON.stringify({ id, code: params.code }) + "\n");
			});
			if (!resp.ok) throw new Error(resp.output);
			return { content: [{ type: "text", text: resp.output }], details: {} };
		} finally {
			unrefKernel();
		}
	},
});

export default function (pi: ExtensionAPI) {
	pi.registerTool(evalTool);
}
