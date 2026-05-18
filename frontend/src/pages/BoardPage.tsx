import { useParams } from 'react-router-dom';

export default function BoardPage() {
  const { boardId } = useParams();

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold text-gray-900">Board {boardId}</h1>
      <p className="text-gray-500 mt-1">Board detail view — coming soon</p>
    </div>
  );
}
