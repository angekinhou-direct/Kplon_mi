import Modal from "./Modal";
import { SHORTCUTS } from "@/hooks/shortcuts";

export default function ShortcutsModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Modal open={open} title="Raccourcis clavier" onClose={onClose} wide>
      <div className="shortcuts">
        {SHORTCUTS.map((g) => (
          <section key={g.group}>
            <h3>{g.group}</h3>
            <dl>
              {g.items.map((s) => (
                <div className="shortcut" key={s.keys.join()}>
                  <dt>
                    {s.keys.map((k, i) => (
                      <span key={i}>
                        {i > 0 && <span className="muted"> puis </span>}
                        <kbd>{k}</kbd>
                      </span>
                    ))}
                  </dt>
                  <dd>{s.label}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
      </div>
    </Modal>
  );
}
