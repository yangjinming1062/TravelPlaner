import { Link } from 'react-router-dom';
import { Button } from '@/components/ui/button';

export default function NotFound() {
  return (
    <main className="mx-auto max-w-xl px-4 py-20 text-center">
      <h1 className="text-3xl font-bold">页面未找到</h1>
      <Button asChild className="mt-5">
        <Link to="/">返回首页</Link>
      </Button>
    </main>
  );
}
