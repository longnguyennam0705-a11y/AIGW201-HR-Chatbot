// Round icon shown next to bot messages and on the welcome screen
// Props: large = true for the bigger welcome-screen version
export default function BotAvatar({ large = false }) {
  const boxSize = large ? "w-12 h-12" : "w-8 h-8";
  const iconSize = large ? "w-6 h-6" : "w-4 h-4";

  return (
    <div
      className={`${boxSize} shrink-0 rounded-full bg-gray-900 text-white flex items-center justify-center`}
    >
      {/* Four-point star */}
      <svg viewBox="0 0 24 24" fill="currentColor" className={iconSize}>
        <path d="M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4z" />
      </svg>
    </div>
  );
}
