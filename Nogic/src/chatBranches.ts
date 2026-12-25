import type { ChatMessage } from "@/chatMessageTypes.ts";

export function messageNodeId(message: ChatMessage): string | null {
  return message.persistedId ?? message.id ?? null;
}

export function latestMessageId(messages: ChatMessage[]): string | null {
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    const id = messageNodeId(messages[index]);
    if (id) return id;
  }
  return null;
}

export function activeBranchMessages(
  messages: ChatMessage[],
  activeLeafId: string | null,
): ChatMessage[] {
  const indexById = new Map<string, number>();
  messages.forEach((message, index) => {
    if (message.id) indexById.set(message.id, index);
    if (message.persistedId) indexById.set(message.persistedId, index);
  });

  const leafId =
    activeLeafId && indexById.has(activeLeafId)
      ? activeLeafId
      : latestMessageId(messages);
  const branch: ChatMessage[] = [];
  const visited = new Set<number>();
  let currentIndex = leafId ? indexById.get(leafId) : undefined;

  while (currentIndex !== undefined && !visited.has(currentIndex)) {
    visited.add(currentIndex);
    const current = messages[currentIndex];
    branch.push(current);
    const parentId =
      current.parent_id === undefined && currentIndex > 0
        ? messageNodeId(messages[currentIndex - 1])
        : current.parent_id;
    currentIndex =
      typeof parentId === "string" ? indexById.get(parentId) : undefined;
  }

  branch.reverse();
  const included = new Set(branch);
  const transient = messages.filter(
    (message) => message.parent_id === undefined && !included.has(message),
  );
  return [...branch, ...transient];
}

export function messageSiblings(
  messages: ChatMessage[],
  message: ChatMessage,
): ChatMessage[] {
  const parentId = message.parent_id ?? null;
  return messages.filter(
    (candidate) =>
      messageNodeId(candidate) !== null &&
      candidate.parent_id === parentId,
  );
}

export function latestDescendantLeafId(
  messages: ChatMessage[],
  rootId: string,
): string | null {
  const childIds = new Map<string, string[]>();
  const indexById = new Map<string, number>();
  messages.forEach((message, index) => {
    const id = messageNodeId(message);
    if (!id) return;
    indexById.set(id, index);
    if (typeof message.parent_id === "string") {
      const children = childIds.get(message.parent_id) ?? [];
      children.push(id);
      childIds.set(message.parent_id, children);
    }
  });

  const visited = new Set<string>();
  const stack = [rootId];
  const leaves: string[] = [];
  while (stack.length > 0) {
    const id = stack.pop();
    if (!id || visited.has(id)) continue;
    visited.add(id);
    const children = childIds.get(id) ?? [];
    if (children.length === 0) {
      leaves.push(id);
    } else {
      stack.push(...children);
    }
  }
  return leaves.reduce<string | null>((latest, id) => {
    if (!latest) return id;
    return (indexById.get(id) ?? -1) > (indexById.get(latest) ?? -1)
      ? id
      : latest;
  }, null);
}
