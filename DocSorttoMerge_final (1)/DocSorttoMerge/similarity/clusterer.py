def create_clusters(similarity_matrix, threshold=0.85):
    clusters = []
    visited = set()

    n = len(similarity_matrix)

    for i in range(n):
        if i in visited:
            continue

        cluster = [i]
        for j in range(n):
            if i != j and similarity_matrix[i][j] >= threshold:
                cluster.append(j)
                visited.add(j)

        visited.add(i)
        clusters.append(cluster)

    return clusters
